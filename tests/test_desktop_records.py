"""D2C read-only records, using real Qt widgets and disposable catalogues."""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import Mock

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QAbstractItemView

from personal_librarian.catalogue.migrations import MIGRATIONS
from personal_librarian.desktop.main_window import MainWindow
from personal_librarian.desktop.services import DesktopDataService
from tests.record_fixtures import populate
from tests.review_fixtures import review_fixture


class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.service = review_fixture(self.root)
        self.original = self.fingerprint()
        populate(self.service)
        self.window = MainWindow(self.service)
        self.window.show()
        self.window.activateWindow()
        self.settle()
        self.addCleanup(self.finish)
        self.decisions, self.plans, self.quarantine, self.backups = self.window.pages[4:]

    def fingerprint(self):
        files = [self.service.database_path, *(self.root / "synthetic-images").rglob("*.png")]
        return {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}

    def finish(self):
        self.window.close()
        self.settle()
        self.assertEqual(self.fingerprint(), self.original)

    def settle(self):
        end = time.monotonic() + 10
        stable = 0
        while stable < 4:
            self.app.processEvents()
            self.assertLess(time.monotonic(), end)
            stable = stable + 1 if QThreadPool.globalInstance().activeThreadCount() == 0 else 0
            QTest.qWait(10)

    def open_page(self, index):
        self.window.navigation.setCurrentRow(index)
        self.settle()
        page = self.window.pages[index]
        self.assertIs(self.window.stack.currentWidget(), page)
        return page

    def test_keyboard_navigation_and_read_only_evidence_at_all_sizes(self):
        for width, height in ((1040, 840), (1280, 840), (1920, 1080)):
            self.window.resize(width, height)
            for index in range(4, 8):
                with self.subTest(width=width, section=index):
                    page = self.open_page(index)
                    self.assertEqual((self.window.width(), self.window.height()), (width, height))
                    self.assertFalse(page.findChildren(QPushButton))
                    self.assertEqual(page.table.editTriggers(), QAbstractItemView.NoEditTriggers)
                    self.assertTrue(page.inspector.raw.isReadOnly())
                    self.assertTrue(page.inspector.overview.isReadOnly())
                    self.assertTrue(page.table.viewport().rect().contains(
                        page.table.visualItemRect(page.table.item(0, 0))))
                    page.inspector.setCurrentIndex(0)
                    page.search.setFocus()
                    for target in (page.category, page.table, page.inspector.tabBar()):
                        QTest.keyClick(self.app.focusWidget(), Qt.Key_Tab)
                        self.app.processEvents()
                        self.assertTrue(target.hasFocus(), repr(self.app.focusWidget()))
                    QTest.keyClick(page.inspector.tabBar(), Qt.Key_Right)
                    self.app.processEvents()
                    self.assertEqual(page.inspector.currentIndex(), 1)
                    QTest.keyClick(self.app.focusWidget(), Qt.Key_Tab)
                    self.app.processEvents()
                    pane = page.inspector.raw
                    self.assertTrue(pane.hasFocus(), repr(self.app.focusWidget()))
                    self.assertTrue(pane.accessibleName())
                    QTest.keyClick(pane, Qt.Key_End, Qt.ControlModifier)
                    # Ctrl+End reveals the last line, not the trailing document margin.
                    self.assertTrue(pane.textCursor().atEnd())
                    self.assertTrue(pane.viewport().rect().contains(pane.cursorRect()))
                    self.assertLessEqual(pane.verticalScrollBar().maximum() - pane.verticalScrollBar().value(),
                                         pane.document().documentMargin())
                    self.assertEqual(json.loads(pane.toPlainText())["record"], page.rows[0])
                    page.table.setFocus()
                    QTest.keyClick(page.table, Qt.Key_End)
                    self.app.processEvents()
                    self.assertEqual(page.table.horizontalScrollBar().value(),
                                     page.table.horizontalScrollBar().maximum())

    def test_search_is_local_preserves_raw_lineage_and_handles_literal_text(self):
        row = self.service.decisions.return_value[0]
        row.update(reason="Σπίτι <img src='missing'> " + "α" * 600, secondary_related_event_id="prior-02")
        page = self.open_page(4)
        self.service.decisions.assert_called_once_with(limit=100)
        for term in ("σπίτι", "prior-02", "decision-5", "Display / export", "Νίκη"):
            page.search.setText(term)
            self.assertTrue(page.rows)
        page.search.setText("prior-02")
        self.assertEqual(page.rows, [row])
        self.assertIn(row["reason"], page.inspector.overview.toPlainText())
        self.assertEqual(json.loads(page.inspector.raw.toPlainText())["record"], row)
        page.search.setText("no such event")
        self.assertIn("No matches", page.message.text())
        self.assertFalse(page.inspector.raw.toPlainText())
        page.search.clear()
        for action in ("approve", "nominate", "reject", "abstain", "supersede"):
            page.category.setCurrentIndex(page.category.findData(action))
            self.assertEqual([r["action"] for r in page.rows], [action])
        self.service.decisions.assert_called_once_with(limit=100)

    def test_proposals_and_execution_states_remain_distinct(self):
        for index in (5, 6):
            page = self.open_page(index)
            for i, row in enumerate(page.rows):
                page.table.setCurrentCell(i, 0)
                self.settle()
                text = page.inspector.overview.toPlainText()
                self.assertIn(row["status"].replace("_", " ").capitalize(), text)
                self.assertIn(row[page.identity], text)
                self.assertIn("Κυκλάδες", text)
                if index == 5:
                    self.assertIn("Proposed location", text)
                if row.get("failure_reason"):
                    self.assertIn(row["failure_reason"], text)
                raw = json.loads(page.inspector.raw.toPlainText())
                self.assertEqual(raw["detail"][page.identity], row[page.identity])
        self.service.plans.assert_called_once_with(limit=50)
        self.service.quarantine.assert_called_once_with(limit=100)

    def test_out_of_order_refresh_selection_failure_and_identity_mismatch(self):
        for page in (self.plans, self.quarantine):
            pending = []
            page.run_async = lambda op, done: pending.append((op, done))
            page.refresh()
            page.refresh()
            self.assertFalse(page.rows)
            self.assertIn("Loading", page.message.text())
            op, done = pending[1]
            done(op())
            row = page.rows[0]
            old, receive = pending[2]
            page.table.setCurrentCell(1, 0)
            new, receive_new = pending[3]
            receive_new(new())
            accepted = page.inspector.raw.toPlainText()
            self.assertIn(page.rows[1][page.identity], accepted)
            receive(old())
            receive((old()[0], None, "old failure"))
            pending[0][1](pending[0][0]())
            self.assertEqual(accepted, page.inspector.raw.toPlainText())
            page.table.setCurrentCell(0, 0)
            current, deliver = pending[-1]
            generation, value, _ = current()
            deliver((generation, {**value, page.identity: "unrelated"}, ""))
            self.assertIn("mismatch", page.inspector.overview.toPlainText())
            self.assertNotIn("unrelated", page.inspector.raw.toPlainText())
            page.detail_loader = Mock(side_effect=ValueError("synthetic failure"))
            page.table.setCurrentCell(1, 0)
            pending[-1][1](pending[-1][0]())
            self.assertIn("synthetic failure", page.inspector.overview.toPlainText())
            page.search.setText("no such record")
            deliver((generation, value, ""))
            self.assertNotIn(row[page.identity], page.inspector.raw.toPlainText())
            self.assertFalse(page.rows)

    def test_backup_creation_evidence_is_separate_from_health_and_readiness(self):
        page = self.open_page(7)
        health = page.inspector.health.toPlainText()
        self.assertIn("NOT_ASSESSED", health)
        self.assertIn("Independent drive unavailable", health)
        self.assertIn("Accepted at creation", page.inspector.overview.toPlainText())
        self.assertIn("cd" * 32, page.inspector.raw.toPlainText())
        for status in ("WARN", "FAIL", "PASS", None):
            report = self.service.backups.return_value
            report["health"] = dict(summary=status)
            report["independent"] = dict(backups=[dict(backup_id="other", backup_class="independent-local")])
            page._loaded(report)
            page.table.setCurrentCell(1, 0)
            self.assertIn("Not recorded", page.inspector.overview.toPlainText())
            self.assertNotIn("Accepted", page.inspector.overview.toPlainText())
            self.assertNotIn("coast-2026", page.inspector.raw.toPlainText())
            self.assertIn("Not assessed", page.inspector.health.toPlainText())
        page.loader = Mock(side_effect=RuntimeError("Offline"))
        page.refresh()
        self.settle()
        self.assertIn("Offline", page.inspector.overview.toPlainText())
        self.assertFalse(page.rows)
        self.assertFalse(page.inspector.raw.toPlainText())
        self.assertNotIn("other", page.inspector.health.toPlainText())

    def test_schema_nine_legacy_records_are_read_only(self):
        root = self.root / "legacy"
        db = root / "catalogue/personal_librarian.sqlite3"
        db.parent.mkdir(parents=True)
        connection = sqlite3.connect(db)
        try:
            for migration in MIGRATIONS[:9]:
                connection.executescript(migration.sql)
                connection.execute("INSERT INTO schema_migrations(version,name) VALUES(?,?)",
                                   (migration.version, migration.name))
            connection.commit()
        finally:
            connection.close()
        original = db.read_bytes()
        service = DesktopDataService(root)
        self.assertEqual(service.schema_capabilities()["schema_version"], 9)
        self.decisions._loaded(service.decisions(limit=100))
        self.plans._loaded(service.plans(limit=50))
        self.quarantine._loaded(service.quarantine(limit=100))
        self.backups._loaded(service.backups())
        for page in self.window.pages[4:]:
            self.assertFalse(page.rows)
        self.assertEqual(original, db.read_bytes())
