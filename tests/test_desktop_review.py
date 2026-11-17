"""D2B real-widget authority, identity, async and reachability regressions."""
from __future__ import annotations

import copy
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PySide6.QtCore import QPoint, Qt, QThreadPool, QTimer
from PySide6.QtGui import QColor, QFontDatabase, QImage
from PySide6.QtTest import QTest, QSignalSpy
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton
from personal_librarian.desktop.main_window import MainWindow, ReviewPage, ReviewImageRequest
from personal_librarian.desktop.preferences import UiPreferences
from tests.review_fixtures import review_fixture


class CapturingPool:
    def __init__(self):
        self.tasks = []

    def start(self, task):
        self.tasks.append(task)


class ReviewPresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        if sys.platform == "win32":
            for name in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / name)) >= 0

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.service = review_fixture(Path(self.temp.name))
        self.database_hash = self.digest()

    def tearDown(self):
        self.assertTrue(QThreadPool.globalInstance().waitForDone(5000))
        self.app.processEvents()

    def digest(self):
        return hashlib.sha256(self.service.database_path.read_bytes()).hexdigest()

    def page(self, similar=False, *, real_pool=False):
        page = ReviewPage(self.service, similar=similar, preferences=UiPreferences())
        self.addCleanup(page.close)
        if not real_pool:
            page.pool = CapturingPool()
        return page

    def detail(self, similar=False, count=None):
        groups = (self.service.similar_reviews(status=None, limit=50, offset=0) if similar else
                  self.service.exact_reviews(status=None, limit=50, offset=0))
        identity = groups["items"][0]["context_id"]
        result = self.service.similar_detail(identity) if similar else self.service.exact_detail(identity)
        if count is not None:
            original = result["physical_instances"]
            result["physical_instances"] = []
            for index in range(count):
                item = copy.deepcopy(original[index % len(original)])
                item["physical_instance_id"] = 1000 + index
                if similar:
                    item["content_identity_id"] = 2000 + index
                result["physical_instances"].append(item)
            if similar:
                result["unique_contents"] = count
        return result

    @staticmethod
    def image(colour="red"):
        image = QImage(80, 60, QImage.Format_RGB32)
        image.fill(QColor(colour))
        return image

    def settle(self):
        self.assertTrue(QThreadPool.globalInstance().waitForDone(5000))
        for _ in range(4):
            self.app.processEvents()

    def test_exact_does_not_select_nominate_or_approve_on_load(self):
        page = self.page()
        page._decision_health_loaded(True)
        page._detail_loaded(self.detail())
        self.assertEqual(page.instances.currentRow(), -1)
        self.assertFalse(page.nominate_button.isEnabled())
        self.assertFalse(page.approve_button.isEnabled())
        self.assertTrue(page.abstain_button.isEnabled())
        self.assertEqual(len(page.pool.tasks), 2)  # Existing bounded thumbnail strip only.
        self.assertTrue(page.selected_preview.image.isNull())
        self.assertEqual(self.digest(), self.database_hash)

    def test_exact_scopes_health_and_default_cancel_are_preserved(self):
        page = self.page()
        page._detail_loaded(self.detail())
        page.instances.selectRow(0)
        self.assertFalse(page.nominate_button.isEnabled())
        page._decision_health_loaded(True)
        self.assertTrue(page.nominate_button.isEnabled())
        self.assertFalse(page.approve_button.isEnabled())
        self.assertEqual([page.scope.itemData(i) for i in range(page.scope.count())], ["archival", "display_export"])
        page.actor.setText("Synthetic reviewer")
        page.reason.setText("Synthetic inspection")
        defaults = []
        def cancel(dialog):
            defaults.append(dialog.defaultButton() == dialog.button(QMessageBox.Cancel))
            return QMessageBox.Cancel
        with mock.patch.object(QMessageBox, "exec", cancel), mock.patch.object(self.service, "nominate") as nominate:
            page._decision("nominate")
            nominate.assert_not_called()
        self.assertEqual(defaults, [True])
        self.assertEqual(self.digest(), self.database_hash)

    def test_exact_history_uses_existing_section_signal(self):
        page = self.page()
        spy = QSignalSpy(page.history_requested)
        button = next(b for b in page.findChildren(QPushButton) if b.text() == "View append-only decision history")
        button.click()
        self.assertEqual(spy.count(), 1)
        self.assertEqual(self.digest(), self.database_hash)

    def test_similar_has_no_archival_display_fields_or_owner_actions(self):
        page = self.page(True)
        page._detail_loaded(self.detail(True))
        headers = [page.instances.horizontalHeaderItem(i).text() for i in range(page.instances.columnCount())]
        self.assertNotIn("Archival", headers)
        self.assertNotIn("Display", headers)
        self.assertTrue(page.decision_widget.isHidden())
        page.instances.selectRow(0)
        self.assertNotIn("Archival", page.selected_preview.metadata.text())
        self.assertNotIn("Display:", page.previews.item(0).toolTip())
        self.assertIn("pHash", page.detail_label.text())
        self.assertIn("Analysis:", page.detail_label.text())

    def test_light_table_optional_similar_only_and_preserves_splitter(self):
        exact = self.page()
        self.assertTrue(exact.light_table_button.isHidden())
        page = self.page(True)
        page.resize(1040, 840); page.show(); self.app.processEvents()
        page._detail_loaded(self.detail(True)); self.app.processEvents()
        original = page.splitter.sizes()
        self.assertFalse(page.light_table_button.isChecked())
        self.assertTrue(page.light_table.isHidden())
        page.light_table_button.click(); self.app.processEvents()
        self.assertTrue(page.groups.isHidden())
        self.assertEqual(page.saved_splitter_sizes(), original)
        self.assertEqual(page.instances.currentRow(), -1)
        page.light_table_button.click(); self.app.processEvents()
        self.assertFalse(page.groups.isHidden())
        self.assertEqual(page.splitter.sizes(), original)
        self.assertEqual(self.digest(), self.database_hash)

    def test_all_returned_members_and_group_sizes_without_unbounded_preload(self):
        for count in (1, 2, 3, 57):
            with self.subTest(count=count):
                page = self.page(True)
                page._detail_loaded(self.detail(True, count))
                self.assertEqual(len(page.pool.tasks), min(12, count))
                self.assertEqual(page.light_table_button.isEnabled(), count >= 2)
                self.assertEqual(page.member_choosers["left"].count(), count)
                if count < 2:
                    continue
                page.light_table_button.click()
                self.assertEqual(len(page.pool.tasks), min(12, count) + 2)
                for index in range(1, count):
                    page.member_next["right"].click()
                self.assertEqual(page.member_choosers["right"].currentIndex(), count - 1)
                self.assertEqual(page._image_requests["right"].binding.physical_instance_id, 1000 + count - 1)
                self.assertEqual(page.member_positions["right"].text(), f"{count} / {count}")
                self.assertFalse(page.member_next["right"].isEnabled())
                self.assertEqual(page._image_requests["left"].binding.physical_instance_id, 1000)
                self.assertIn("Only returned files", page.member_limits.text())
        self.assertEqual(self.digest(), self.database_hash)

    def test_partial_returned_coverage_large_warning_and_provenance_are_truthful(self):
        detail = self.detail(True, 3)
        detail.update(unique_contents=80, is_large_ambiguous=True, is_over_50=True)
        page = self.page(True); page._detail_loaded(detail)
        self.assertIn("3 represented content identities of 80 reported", page.member_limits.text())
        self.assertIn("large low-confidence", page.detail_label.text())
        self.assertIn("Analysis:", page.light_group_evidence.text())
        page.light_table_button.click()
        self.assertEqual(page.member_choosers["right"].count(), 3)

    def test_duplicate_long_names_keep_separate_instance_and_plain_text_metadata(self):
        detail = self.detail(True, 3)
        for item in detail["physical_instances"]:
            item["source"] = "<b>" + "Very long synthetic source " * 12 + "</b>"
        page = self.page(True); page._detail_loaded(detail); page.light_table_button.click()
        labels = [page.member_choosers["left"].itemText(i) for i in range(3)]
        self.assertEqual(len(set(labels)), 3)
        self.assertEqual(page.panes["left"].metadata.textFormat(), Qt.PlainText)
        self.assertIn("<b>", page.panes["left"].metadata.text())
        self.assertEqual(page.panes["left"].metadata.minimumWidth(), 0)

    def test_pane_callbacks_bind_instance_path_context_generation_and_slot(self):
        page = self.page(True); page._detail_loaded(self.detail(True)); page.light_table_button.click()
        left, right = page._image_requests["left"], page._image_requests["right"]
        page._pane_loaded(right, self.image("green"), "")
        page._pane_loaded(left, self.image("red"), "")
        self.assertEqual(page.panes["left"].image.pixelColor(1, 1), QColor("red"))
        self.assertEqual(page.panes["right"].image.pixelColor(1, 1), QColor("green"))
        page.member_next["left"].click()
        self.assertTrue(page.panes["left"].image.isNull())
        page._pane_loaded(left, self.image("blue"), "")
        self.assertTrue(page.panes["left"].image.isNull())
        page.member_previous["left"].click()  # A -> B -> A must reject the first A request.
        page._pane_loaded(left, self.image("blue"), "")
        self.assertTrue(page.panes["left"].image.isNull())
        token = page._image_requests["left"]
        from dataclasses import replace
        for bad_binding in (replace(token.binding, source_path="wrong.png"),
                            replace(token.binding, physical_instance_id=999),
                            replace(token.binding, context_id=999),
                            replace(token.binding, generation=999)):
            page._pane_loaded(replace(token, binding=bad_binding), self.image("blue"), "")
            self.assertTrue(page.panes["left"].image.isNull())

    def test_error_and_null_results_clear_previous_image_without_substitution(self):
        page = self.page(True); page._detail_loaded(self.detail(True)); page.light_table_button.click()
        token = page._image_requests["left"]
        page._pane_loaded(token, self.image("red"), "")
        page.member_next["left"].click()
        current = page._image_requests["left"]
        for image, error in ((self.image("green"), "Synthetic decoding failure"), (QImage(), "")):
            page._pane_loaded(current, image, error)
            self.assertTrue(page.panes["left"].image.isNull())
            self.assertFalse(page.panes["left"].enlarge_button.isEnabled())
            self.assertIn("No other image", page.panes["left"].image_label.text())

    def test_missing_path_never_schedules_another_member(self):
        detail = self.detail(True)
        detail["physical_instances"][0]["current_observed_path"] = None
        page = self.page(True); page._detail_loaded(detail)
        count = len(page.pool.tasks)
        page.light_table_button.click()
        self.assertEqual(len(page.pool.tasks), count + 1)
        self.assertTrue(page.panes["left"].image.isNull())
        self.assertIn("unavailable", page.panes["left"].image_label.text())

    def test_return_on_member_beyond_thumbnail_strip_opens_that_member_only(self):
        page = self.page(True); page._detail_loaded(self.detail(True, 20))
        page.resize(1040, 840); page.show(); self.app.processEvents()
        page.instances.selectRow(15)
        page.instances.setFocus(); self.app.processEvents()
        QTest.keyClick(page.instances, Qt.Key_Return)
        self.assertEqual(page._image_requests["dialog"].binding.physical_instance_id, 1015)
        self.assertEqual(page.previews.currentRow(), -1)

    def test_group_refresh_invalidates_all_preview_slots(self):
        page = self.page(True); detail = self.detail(True)
        page._detail_loaded(detail); page.light_table_button.click()
        token = page._image_requests["left"]
        page._clear_detail("Loading next group…")
        page._pane_loaded(token, self.image(), "")
        self.assertTrue(page.panes["left"].image.isNull())
        self.assertFalse(page.light_table_button.isEnabled())
        page._detail_loaded(detail); page.light_table_button.click()
        page._pane_loaded(token, self.image(), "")
        self.assertTrue(page.panes["left"].image.isNull())

    def test_large_preview_out_of_order_and_group_changes_do_not_open_stale_dialogs(self):
        page = self.page(); detail = self.detail()
        page._detail_loaded(detail)
        page._open_preview_index(0); old = page.pool.tasks[-1].token
        page._open_preview_index(1); current = page.pool.tasks[-1].token
        with mock.patch("personal_librarian.desktop.main_window.ImageViewerDialog") as viewer:
            page._large_preview_loaded(old, self.image(), "")
            viewer.assert_not_called()
            page._large_preview_loaded(current, self.image(), "")
            self.assertEqual(viewer.call_count, 1)
            page._large_preview_loaded(current, self.image(), "")
            self.assertEqual(viewer.call_count, 1)
            page._open_preview_index(0); stale = page.pool.tasks[-1].token
            page._detail_loaded(detail)
            page._large_preview_loaded(stale, self.image(), "")
            self.assertEqual(viewer.call_count, 1)

    def test_large_preview_error_and_selection_change_do_not_show_other_file(self):
        page = self.page(); page._detail_loaded(self.detail())
        with mock.patch("personal_librarian.desktop.main_window.ImageViewerDialog") as viewer, mock.patch.object(page, "show_error") as error:
            page._open_preview_index(0); token = page.pool.tasks[-1].token
            page._large_preview_loaded(token, self.image(), "Synthetic failure")
            viewer.assert_not_called(); error.assert_called_once()
            page._open_preview_index(0); token = page.pool.tasks[-1].token
            page.instances.selectRow(1)
            page._large_preview_loaded(token, self.image(), "")
            viewer.assert_not_called()

    def test_stale_page_and_detail_success_or_error_cannot_replace_new_selection(self):
        page = self.page(True)
        callbacks = []
        page.run_async = lambda op, done: callbacks.append((op, done))
        page.refresh(); first = callbacks[-1]
        page.refresh(); current = callbacks[-1]
        current[1](current[0]()); expected = list(page.items)
        first[1]((1, None, "stale failure"))
        self.assertEqual(page.items, expected)
        page.groups.selectRow(0); first_detail = callbacks[-1]
        page._group_selected(); second_detail = callbacks[-1]
        second_detail[1](second_detail[0]())
        generation = page._preview_generation
        first_detail[1](first_detail[0]())
        self.assertEqual(page._preview_generation, generation)
        self.assertIsNotNone(page.detail)

    def test_empty_loading_and_failed_page_states_are_explicit(self):
        page = self.page(True)
        page.run_async = lambda op, done: done(op())
        with mock.patch.object(self.service, "similar_reviews", side_effect=RuntimeError("Synthetic unavailable")):
            page.refresh()
        self.assertEqual(page.groups.rowCount(), 0)
        self.assertIn("unavailable", page.detail_label.text())
        self.assertFalse(page.next.isEnabled())
        page._groups_loaded({"items": [], "total_matching": 0})
        self.assertIn("No review groups", page.detail_label.text())
        page.run_async = mock.Mock()
        page.refresh()
        self.assertIn("Loading", page.detail_label.text())

    def test_late_health_result_cannot_enable_decisions_after_new_refresh(self):
        page = self.page()
        page.run_async = mock.Mock()
        page.refresh(); page.refresh()
        page._detail_loaded(self.detail()); page.instances.selectRow(0)
        page._health_result((1, True, None))
        self.assertFalse(page.nominate_button.isEnabled())
        page._health_result((2, True, "Synthetic health failure"))
        self.assertFalse(page.nominate_button.isEnabled())
        page._health_result((2, True, None))
        self.assertTrue(page.nominate_button.isEnabled())

    def test_schema_nine_review_uses_existing_read_contract_without_migration(self):
        import sqlite3
        from personal_librarian.catalogue.migrations import MIGRATIONS
        from personal_librarian.desktop.services import DesktopDataService
        root = Path(self.temp.name) / "schema-nine"
        (root / "catalogue").mkdir(parents=True)
        database = root / "catalogue" / "personal_librarian.sqlite3"
        connection = sqlite3.connect(database)
        for migration in MIGRATIONS[:9]:
            escaped = migration.name.replace("'", "''")
            connection.executescript("BEGIN IMMEDIATE;\n" + migration.sql +
                f"\nINSERT INTO schema_migrations(version,name) VALUES({migration.version},'{escaped}');\nCOMMIT;")
        connection.close()
        before = hashlib.sha256(database.read_bytes()).hexdigest()
        service = DesktopDataService(root)
        self.assertEqual(service.schema_capabilities()["schema_version"], 9)
        for similar in (False, True):
            page = ReviewPage(service, similar=similar, preferences=UiPreferences())
            self.addCleanup(page.close)
            page.run_async = lambda op, done: done(op())
            page.refresh()
            self.assertEqual(page.groups.rowCount(), 0)
            self.assertIn("No review groups", page.detail_label.text())
        self.assertEqual(hashlib.sha256(database.read_bytes()).hexdigest(), before)

    def test_real_async_preview_and_read_workers_finish_on_synthetic_schema_ten(self):
        page = self.page(True, real_pool=True)
        page.refresh(); self.settle()
        self.assertEqual(page.groups.rowCount(), 1)
        page.groups.selectRow(0); self.settle()
        page.light_table_button.click(); self.settle()
        self.assertFalse(page.panes["left"].image.isNull())
        self.assertFalse(page.panes["right"].image.isNull())
        self.assertTrue(page.preview_bindings_match_detail())
        self.assertEqual(self.digest(), self.database_hash)

    def test_close_while_real_preview_pending_rejects_late_result(self):
        page = self.page(True, real_pool=True)
        page.resize(1040, 840); page.show()
        page._detail_loaded(self.detail(True)); self.settle()
        entered, release = threading.Event(), threading.Event()
        original = page.detail_thumbnail_service.load
        def delayed(*args, **kwargs):
            entered.set()
            if not release.wait(5):
                raise RuntimeError("Synthetic deadline")
            return original(*args, **kwargs)
        with mock.patch.object(page.detail_thumbnail_service, "load", side_effect=delayed):
            try:
                page.instances.selectRow(0)
                self.assertTrue(entered.wait(2))
                token = page._image_requests["selected"]
                ticks = []
                QTimer.singleShot(0, lambda: ticks.append(True)); self.app.processEvents()
                self.assertEqual(ticks, [True])
                page.close()
            finally:
                release.set(); self.settle()
        self.assertIsNone(page._request_item(token))
        self.assertTrue(page.selected_preview.image.isNull())

    def test_hiding_and_restoring_page_keeps_completed_preview_enlargement_available(self):
        page = self.page(); page._detail_loaded(self.detail())
        page.resize(1040, 840); page.show(); self.app.processEvents()
        page.instances.selectRow(0)
        token = page._image_requests["selected"]
        page._pane_loaded(token, self.image(), "")
        page.hide(); self.app.processEvents()
        page.show(); self.app.processEvents()
        self.assertTrue(page.selected_preview.enlarge_button.isEnabled())
        with mock.patch("personal_librarian.desktop.main_window.ImageViewerDialog") as viewer:
            page.selected_preview.enlarge_button.click()
            viewer.assert_called_once()

    def test_real_invalid_preview_path_fails_closed_without_other_image(self):
        detail = self.detail(True)
        detail["physical_instances"][0]["current_observed_path"] = str(Path(self.temp.name) / "missing.png")
        page = self.page(True, real_pool=True)
        page._detail_loaded(detail); page.light_table_button.click(); self.settle()
        self.assertTrue(page.panes["left"].image.isNull())
        self.assertFalse(page.panes["right"].image.isNull())
        self.assertIn("unavailable", page.panes["left"].image_label.text())

    def test_rows_actions_and_keyboard_navigation_reachable_at_three_sizes_without_mutation(self):
        for width, height in ((1040, 840), (1280, 840), (1920, 1080)):
            with self.subTest(viewport=(width, height)):
                page = self.page(); page._detail_loaded(self.detail())
                page._decision_health_loaded(True)
                page.resize(width, height); page.show(); self.app.processEvents()
                page.detail_scroll.ensureWidgetVisible(page.instances)
                self.app.processEvents()
                row = page.instances.visualRect(page.instances.model().index(0, 0))
                self.assertTrue(page.instances.viewport().rect().contains(row))
                QTest.mouseClick(page.instances.viewport(), Qt.LeftButton, pos=row.center())
                self.assertEqual(page.instances.currentRow(), 0)
                QTest.keyClick(page.instances, Qt.Key_Down)
                self.assertEqual(page.instances.currentRow(), 1)
                page.detail_scroll.verticalScrollBar().setValue(page.detail_scroll.verticalScrollBar().maximum())
                self.app.processEvents()
                for button in (page.nominate_button, page.approve_button, page.abstain_button):
                    rect = button.rect().translated(button.mapTo(page.detail_scroll.viewport(), QPoint()))
                    self.assertTrue(page.detail_scroll.viewport().rect().contains(rect), (button.text(), rect))
                page.actor.setFocus(); self.app.processEvents()
                seen = []
                for _ in range(12):
                    focused = self.app.focusWidget()
                    seen.append(focused)
                    if focused is page.nominate_button:
                        rect = focused.rect().translated(focused.mapTo(page.detail_scroll.viewport(), QPoint()))
                        self.assertTrue(page.detail_scroll.viewport().rect().contains(rect))
                        break
                    QTest.keyClick(focused, Qt.Key_Tab); self.app.processEvents()
                self.assertIn(page.nominate_button, seen)
                page.close()
        self.assertEqual(self.digest(), self.database_hash)

    def test_light_table_keyboard_choosers_and_return_at_all_sizes(self):
        for width, height in ((1040, 840), (1280, 840), (1920, 1080)):
            page = self.page(True); page._detail_loaded(self.detail(True))
            page.resize(width, height); page.show(); self.app.processEvents()
            page.light_table_button.click(); self.app.processEvents()
            chooser = page.member_choosers["right"]
            chooser.setFocus(); QTest.keyClick(chooser, Qt.Key_Down); self.app.processEvents()
            self.assertEqual(chooser.currentIndex(), 2)
            self.assertEqual(page.member_choosers["left"].currentIndex(), 0)
            for pane in (page.panes["left"], page.panes["right"]):
                page.detail_scroll.ensureWidgetVisible(pane.image_label)
                self.app.processEvents()
                rect = pane.image_label.rect().translated(pane.image_label.mapTo(page.detail_scroll.viewport(), QPoint()))
                self.assertTrue(page.detail_scroll.viewport().rect().contains(rect))
            page.light_table_button.click(); self.app.processEvents()
            self.assertTrue(page.light_table.isHidden())
            self.assertTrue(page.decision_widget.isHidden())
            self.assertTrue(chooser.accessibleName())
            page.close()
        self.assertEqual(self.digest(), self.database_hash)

    def test_real_shell_reaches_exact_actions_and_light_table_images_at_all_sizes(self):
        window = MainWindow(self.service)
        self.addCleanup(window.close)
        window.show(); self.settle()
        for width, height in ((1040, 840), (1280, 840), (1920, 1080)):
            window.resize(width, height)
            window.navigation.setCurrentRow(2); self.settle()
            exact = window.pages[2]
            exact.groups.selectRow(0); self.settle()
            exact.instances.selectRow(0); self.settle()
            exact.detail_scroll.verticalScrollBar().setValue(exact.detail_scroll.verticalScrollBar().maximum())
            self.app.processEvents()
            self.assertEqual((window.width(), window.height()), (width, height))
            for button in (exact.nominate_button, exact.approve_button, exact.reject_button,
                           exact.supersede_button, exact.abstain_button):
                rect = button.rect().translated(button.mapTo(exact.detail_scroll.viewport(), QPoint()))
                self.assertTrue(exact.detail_scroll.viewport().rect().contains(rect), (width, button.text(), rect))
            window.navigation.setCurrentRow(3); self.settle()
            similar = window.pages[3]
            similar.groups.selectRow(0); self.settle()
            similar.light_table_button.click(); self.settle()
            for slot in ("left", "right"):
                image = similar.panes[slot].image_label
                similar.detail_scroll.ensureWidgetVisible(image); self.app.processEvents()
                rect = image.rect().translated(image.mapTo(similar.detail_scroll.viewport(), QPoint()))
                self.assertTrue(similar.detail_scroll.viewport().rect().contains(rect), (width, slot, rect))
                self.assertFalse(similar.panes[slot].image.isNull())
        self.assertEqual(self.digest(), self.database_hash)


if __name__ == "__main__":
    unittest.main()
