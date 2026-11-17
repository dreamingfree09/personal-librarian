"""Create-only synthetic offscreen Qt evidence. Never packaged/native acceptance."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path.cwd().resolve()
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
import PySide6
from PySide6.QtCore import QThreadPool
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPixmap
from PySide6.QtWidgets import QApplication


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--label", choices=("before", "after"), required=True)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--direct-baseline-detail", action="store_true",
                        help="Render the original widgets from a synchronous synthetic service projection; never an async acceptance claim")
    args = parser.parse_args()
    assert not args.direct_baseline_detail or args.label == "before"
    source = args.source_root.resolve()
    assert (source / "src/personal_librarian/desktop/main_window.py").is_file()
    sys.path.insert(0, str(source / "src"))
    from personal_librarian.desktop.main_window import MainWindow
    from personal_librarian.catalogue.database import connect_existing_catalogue
    from tests.review_fixtures import review_fixture
    out = args.output.resolve()
    assert out.is_relative_to(ROOT / "tmp")
    out.mkdir(parents=True, exist_ok=False)
    service = review_fixture(out / "fixture")
    # Published captures must not expose the operator's absolute worktree path.
    # These are paths to our newly-created synthetic fixture only.
    connection = connect_existing_catalogue(service.database_path, read_only=False)
    for row in connection.execute("SELECT physical_instance_id,current_observed_path FROM physical_instances").fetchall():
        relative = Path(row["current_observed_path"]).relative_to(ROOT).as_posix()
        connection.execute("UPDATE physical_instances SET current_observed_path=? WHERE physical_instance_id=?",
                           (relative, row["physical_instance_id"]))
    connection.commit(); connection.close()
    before = hashlib.sha256(service.database_path.read_bytes()).hexdigest()
    app = QApplication.instance() or QApplication([])
    if sys.platform == "win32":
        for name in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / name)) >= 0
    app.setFont(QFont("Segoe UI", 10))
    window = MainWindow(service)
    window.show()

    def settle():
        deadline = time.monotonic() + 10
        stable = 0
        while time.monotonic() < deadline:
            app.processEvents()
            stable = stable + 1 if QThreadPool.globalInstance().activeThreadCount() == 0 else 0
            if stable >= 5:
                return
            time.sleep(.02)
        raise RuntimeError("Synthetic Qt workers did not settle")

    records = []
    for width, height in ((1040, 840), (1280, 840), (1920, 1080)):
        window.resize(width, height)
        settle()
        for section, name in ((2, "exact"), (3, "similar")):
            window.navigation.setCurrentRow(section)
            settle()
            page = window.pages[section]
            page.groups.clearSelection()
            page.groups.setCurrentCell(-1, -1)
            page.groups.selectRow(0)
            settle()
            if args.direct_baseline_detail:
                context = page.items[0]["context_id"]
                detail = service.exact_detail(context) if section == 2 else service.similar_detail(context)
                page._detail_loaded(detail)
                settle()
            assert page.detail is not None and page.instances.rowCount() >= 2
            page.instances.selectRow(0)
            settle()
            modes = (("standard", "light-table") if name == "similar" else ("standard", "owner-actions")) if args.label == "after" else ("standard",)
            for mode in modes:
                if hasattr(page, "light_table_button"):
                    page.light_table_button.setChecked(mode == "light-table")
                    if mode == "light-table":
                        page.member_choosers["right"].setCurrentIndex(2)
                    page.detail_scroll.verticalScrollBar().setValue(0)
                settle()
                if mode == "owner-actions":
                    page.detail_scroll.verticalScrollBar().setValue(page.detail_scroll.verticalScrollBar().maximum())
                    settle()
                assert window.size().width() == width and window.size().height() == height
                assert page.preview_bindings_match_detail()
                assert all(not page.previews.item(i).icon().isNull() for i in range(page.previews.count()))
                shot = window.grab()
                canvas = QPixmap(width, height + 42)
                canvas.fill(QColor("#F5F6F3"))
                painter = QPainter(canvas)
                painter.drawPixmap(0, 42, shot)
                painter.setPen(QColor("#203C3A")); painter.setFont(QFont("Segoe UI", 9))
                painter.drawText(10, 26, f"D2B {args.label.upper()} | SYNTHETIC OFFSCREEN QT | {name.upper()} / {mode.upper()} | NOT PACKAGED OR INTERACTIVE ACCEPTANCE")
                painter.end()
                target = out / f"{args.label}-{name}-{mode}-{width}.png"
                assert canvas.save(str(target))
                records.append({"file": target.name, "window": [width, height],
                                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                                "preview_bindings_valid": True,
                                "returned_files": page.instances.rowCount(),
                                "thumbnail_count": page.previews.count()})
    window.close(); settle()
    after = hashlib.sha256(service.database_path.read_bytes()).hexdigest()
    assert before == after, "Review capture changed disposable catalogue"
    report = {"label": "SYNTHETIC OFFSCREEN QT - NOT INTERACTIVE/PACKAGED ACCEPTANCE",
              "source_head": subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip(),
              "source_dirty": bool(subprocess.check_output(["git", "-C", str(source), "status", "--porcelain"], text=True).strip()),
              "detail_delivery": "direct synthetic service projection - baseline presentation only" if args.direct_baseline_detail else "normal asynchronous Qt review workflow",
              "source_file_hashes": {str(path): hashlib.sha256((source / path).read_bytes()).hexdigest()
                                     for path in (Path("src/personal_librarian/desktop/main_window.py"),)
                                     if (source / path).is_file()},
              "python": platform.python_version(), "pyside": PySide6.__version__,
              "catalogue_unchanged": before == after, "records": records}
    (out / "capture-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
