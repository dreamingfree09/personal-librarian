"""Disposable, non-personal schema-10 review evidence for Qt tests/captures."""
from pathlib import Path

from PIL import Image, ImageDraw

from personal_librarian.catalogue.database import connect_existing_catalogue
from personal_librarian.desktop.services import DesktopDataService
from personal_librarian.production import bootstrap_production
from tests.test_importers import SyntheticEvidence


def review_fixture(root: Path) -> DesktopDataService:
    inputs = root / "inputs"
    inputs.mkdir(parents=True, exist_ok=False)
    evidence = SyntheticEvidence(inputs)
    app_root = root / "app-data"
    bootstrap_production(app_data_root=app_root, baselines=evidence.baselines,
        **{k: v for k, v in evidence.kwargs(root / "unused").items()
           if k not in {"database_path", "baselines"}})
    service = DesktopDataService(app_root)
    connection = connect_existing_catalogue(service.database_path, read_only=False)
    try:
        rows = connection.execute("SELECT physical_instance_id, content_identity_id FROM physical_instances").fetchall()
        for index, row in enumerate(rows):
            folder = root / "synthetic-images" / f"copy-{index + 1}"
            folder.mkdir(parents=True)
            path = folder / "Coastal walk.png"
            identity = int(row["content_identity_id"])
            image = Image.new("RGB", (960, 640), (205, 225, 226))
            draw = ImageDraw.Draw(image)
            draw.ellipse((730, 60, 820, 150), fill=(255, 244, 204))
            draw.polygon([(0, 470), (250 + identity * 12, 190), (530, 410), (960, 220), (960, 640), (0, 640)], fill=(99, 143, 145))
            draw.polygon([(0, 520), (500, 430), (960, 510), (960, 640), (0, 640)], fill=(43, 91, 83))
            image.save(path)
            connection.execute("UPDATE physical_instances SET current_observed_path=?, raw_relative_path=?, extension='.png', size_bytes=? WHERE physical_instance_id=?",
                               (str(path), f"copy-{index + 1}/Coastal walk.png", path.stat().st_size, row["physical_instance_id"]))
        connection.execute("UPDATE sources SET display_name='Synthetic ' || source_key")
        connection.commit()
    finally:
        connection.close()
    return service
