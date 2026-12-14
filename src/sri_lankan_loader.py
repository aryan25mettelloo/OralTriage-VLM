from __future__ import annotations

import zipfile
from pathlib import Path

import pandas as pd
from PIL import Image

from src.data_loader import ALLOWED_EXTENSIONS


SRI_LANKAN_MAPPING = {
    'healthy': 'Healthy',
    'benign': 'Variations from Normal',
    'normal': 'Healthy',
    'opmd': 'Oral Potentially Malignant Disorders',
    'oral potentially malignant disorders': 'Oral Potentially Malignant Disorders',
    'oral cancer': 'Oral Cancer',
    'oral_cancer': 'Oral Cancer',
    'oca': 'Oral Cancer',
}


def _find_column(frame: pd.DataFrame, candidates: tuple[str, ...]) -> str | None:
    for column in frame.columns:
        normalized = str(column).strip().lower().replace('-', '_').replace(' ', '_')
        if normalized in candidates:
            return str(column)
    return None


def _normalise_label(value: object) -> str | None:
    if pd.isna(value):
        return None
    key = str(value).strip().lower().replace('-', ' ').replace('_', ' ')
    return SRI_LANKAN_MAPPING.get(key)


def ingest_sri_lankan_dataset(source_dir: str | Path, output_dir: str | Path) -> pd.DataFrame:
    source_dir = Path(source_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    archive = source_dir / 'Images.zip'
    if archive.exists():
        with zipfile.ZipFile(archive) as zipped:
            zipped.extractall(output_dir)
    elif not any(output_dir.rglob('*')):
        raise FileNotFoundError(
            f'Place Images.zip or extracted images at {source_dir}. '
            'The Sri Lankan dataset requires approval on Zenodo record 10664056.'
        )

    imagewise_candidates = [
        source_dir / 'Imagewise_data.csv',
        source_dir / 'Imagewise data.csv',
        output_dir / 'Imagewise_data.csv',
    ]
    imagewise_path = next((path for path in imagewise_candidates if path.exists()), None)
    if imagewise_path is None:
        raise FileNotFoundError(
            'Imagewise_data.csv was not found. Download it with Images.zip from Zenodo record 10664056.'
        )

    imagewise = pd.read_csv(imagewise_path)
    image_id_column = _find_column(
        imagewise,
        ('image_id', 'image', 'filename', 'file_name', 'name'),
    )
    label_column = _find_column(
        imagewise,
        ('category', 'class', 'label', 'diagnosis', 'clinical_diagnosis'),
    )
    if image_id_column is None or label_column is None:
        raise ValueError(
            f'Could not identify image ID and label columns in {imagewise_path}. '
            f'Available columns: {list(imagewise.columns)}'
        )

    patient_id_column = _find_column(
        imagewise,
        ('patient_id', 'subject_id', 'subject', 'patient'),
    )
    image_to_label: dict[str, str] = {}
    image_to_patient: dict[str, str] = {}
    for _, row in imagewise.iterrows():
        image_name = str(row[image_id_column])
        normalised_name = Path(image_name).name
        label = _normalise_label(row[label_column])
        if label:
            image_to_label[normalised_name] = label
            image_to_label[str(row[image_id_column])] = label
        if patient_id_column is not None and pd.notna(row[patient_id_column]):
            image_to_patient[normalised_name] = str(row[patient_id_column])

    rows = []
    for image_path in sorted(output_dir.rglob('*')):
        if not image_path.is_file() or image_path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue
        try:
            with Image.open(image_path) as image:
                image.verify()
            label = image_to_label.get(image_path.name) or image_to_label.get(image_path.stem)
            patient_id = image_to_patient.get(image_path.name) or image_to_patient.get(image_path.stem)
            if patient_id is None:
                patient_id = f'image_{image_path.stem}'
            if label is not None:
                rows.append({
                    'image_path': str(image_path),
                    'filename': image_path.name,
                    'relative_path': str(image_path.relative_to(output_dir)),
                    'label': label,
                    'patient_id': patient_id,
                    'is_valid': True,
                })
        except Exception:
            continue

    frame = pd.DataFrame(rows)
    if frame.empty:
        raise RuntimeError(
            'No images could be matched to Imagewise_data.csv. '
            'Verify that Images.zip contents and image IDs use the same filenames.'
        )
    return frame
