from __future__ import annotations

from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import pandas as pd
from PIL import Image

from src.data_loader import ALLOWED_EXTENSIONS


BANGLADESH_LABELS = {
    'cancer': 'Cancer',
    'non_cancer': 'Non-Cancer',
}


def load_bangladesh_dataset(archive_path: str | Path, output_dir: str | Path) -> pd.DataFrame:
    archive_path = Path(archive_path)
    output_dir = Path(output_dir)
    if not archive_path.is_file():
        raise FileNotFoundError(f'Bangladesh dataset archive not found: {archive_path}')

    output_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    with ZipFile(archive_path) as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            relative_path = PurePosixPath(entry.filename)
            if relative_path.is_absolute() or '..' in relative_path.parts:
                raise ValueError(f'Unsafe archive path: {entry.filename}')
            suffix = Path(relative_path.name).suffix.lower()
            if suffix not in ALLOWED_EXTENSIONS:
                continue

            parts = [part.lower().replace('-', '_').replace(' ', '_') for part in relative_path.parts]
            label = next((BANGLADESH_LABELS[part] for part in parts if part in BANGLADESH_LABELS), None)
            if label is None:
                continue

            destination = output_dir.joinpath(*relative_path.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, destination.open('wb') as target:
                target.write(source.read())

            try:
                with Image.open(destination) as image:
                    image.verify()
            except Exception:
                destination.unlink(missing_ok=True)
                continue

            institution = relative_path.parts[-3] if len(relative_path.parts) >= 3 else 'unknown'
            rows.append({
                'image_path': str(destination),
                'filename': relative_path.name,
                'relative_path': str(relative_path),
                'label': label,
                'patient_id': 'unknown',
                'institution': institution,
                'is_valid': True,
            })

    frame = pd.DataFrame(rows)
    if frame.empty:
        raise ValueError(
            'No labelled images found. Expected image paths containing Cancer or Non_Cancer folders.'
        )
    return frame
