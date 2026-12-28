"""Capture synthetic read-only Records pages. Run from the D2C worktree."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))

import PySide6
from PySide6.QtCore import QThreadPool
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from tests.record_fixtures import populate


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", type=Path, help="Clean checkout at the reviewed D2B base")
    parser.add_argument("--name", required=True)
    args = parser.parse_args()
    source = (args.before or ROOT).resolve()
    sys.path.insert(0, str(source / "src"))
    from personal_librarian.desktop.main_window import MainWindow
    from tests.review_fixtures import review_fixture
    out = (ROOT / "tmp" / args.name).resolve()
    assert out.is_relative_to(ROOT / "tmp")
    out.mkdir(parents=True, exist_ok=False)
    service = review_fixture(out / "fixture")
    initial = sha(service.database_path)
    populate(service)
    app = QApplication([])
    if sys.platform == "win32":
        for font in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / font)) >= 0
    app.setFont(QFont("Segoe UI", 10))
    window = MainWindow(service)
    window.show()
    mode = "before" if args.before else "after"
    images = {}

    def settle():
        consecutive = 0
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            app.processEvents()
            consecutive = consecutive + 1 if not QThreadPool.globalInstance().activeThreadCount() else 0
            if consecutive >= 5:
                return
            time.sleep(.015)
        raise TimeoutError("Workers did not settle")

    def capture(name):
        settle()
        assert (window.width(), window.height()) == (width, height)
        frame = QPixmap(width, height + 40)
        frame.fill(QColor("#203C3A"))
        painter = QPainter(frame)
        painter.drawPixmap(0, 40, window.grab())
        painter.setPen(QColor("white"))
        painter.setFont(QFont("Segoe UI", 10))
        painter.drawText(15, 26, f"D2C  /  {mode.upper()}  /  {name.upper()}  /  {width} × {height}     ·     "
                         "SYNTHETIC OFFSCREEN QT     ·     NOT PACKAGED ACCEPTANCE")
        painter.end()
        path = out / f"{mode}-{name}-{width}.png"
        assert frame.save(str(path))
        images[path.name] = sha(path)

    for width, height in ((1040, 840), (1280, 840), (1920, 1080)):
        window.resize(width, height)
        settle()
        for index, section in enumerate(("decisions", "plans", "quarantine", "backups"), 4):
            window.navigation.setCurrentRow(index)
            settle()
            page = window.pages[index]
            assert page.rows
            page.table.setCurrentCell(0, 0)
            page.table.setFocus()
            settle()
            if not args.before:
                assert page.rows[0][page.identity] in page.inspector.raw.toPlainText()
                assert "Loading" not in page.inspector.overview.toPlainText()
            capture(section)
            if not args.before and width == 1280:
                page.inspector.setCurrentIndex(1)
                capture(section + "-evidence")
                page.inspector.setCurrentIndex(0)
        if not args.before and width == 1040:
            page.inspector.setCurrentIndex(1)
            capture("backup-manifest")
            page.inspector.setCurrentIndex(2)
            capture("backup-health")
            page.inspector.setCurrentIndex(0)
            page._loaded(dict(operational=dict(backups=[]), independent=dict(backups=[], unavailable=True)))
            capture("empty")
            # Hold completions to make intermediate and out-of-order states observable.
            pending = []
            page.run_async = lambda op, done: pending.append((op, done))
            page.refresh()
            capture("loading")
            page.refresh()
            page._list_ready((page._generation, None, "Synthetic catalogue unavailable"))
            pending[0][1](pending[0][0]())
            assert not page.rows
            capture("error-stale-ignored")
            del page.run_async
            window.navigation.setCurrentRow(4)
            settle()
            history = window.pages[4]
            # Inject a single synthetic long-field projection without changing the fixture.
            history._loaded([dict(history.rows[0], owner="Νίκη", reason="Παραλία · Coastal walk " * 22)])
            history.search.setText("Νίκη")
            capture("long-unicode")
            history.search.clear()
    window.close()
    settle()
    assert initial == sha(service.database_path)
    sources = [source / "src/personal_librarian/desktop" / n for n in
               ("main_window.py", "record_views.py", "quiet_archive.py")]
    sources += [Path(__file__), ROOT / "tests/record_fixtures.py"]
    report = dict(mode=mode, python=sys.version.split()[0], qt=PySide6.__version__,
                  base_or_checkout=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip(),
                  schema=10, source_bytes={p.name: sha(p) for p in sources if p.exists()},
                  database_unchanged=True, images=images)
    (out / f"{mode}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(mode, len(images))


if __name__ == "__main__":
    main()
