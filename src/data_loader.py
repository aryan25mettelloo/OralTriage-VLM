from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Dict, List

import pandas as pd
import numpy as np
from PIL import Image


ALLOWED_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.bmp', '.tif', '.tiff'}


SRI_LANKAN_CLASS_MAP = {
    'healthy': 'Healthy',
    'benign': 'Variations from Normal',
    'opmd': 'Oral Potentially Malignant Disorders',
    'oral cancer': 'Oral Cancer',
    'oca': 'Oral Cancer',
}


@dataclass
class DatasetConfig:
    base_dir: str | Path
    class_map: dict[str, str] | None = None
    expected_extensions: set[str] | None = None

    def __post_init__(self) -> None:
        if self.expected_extensions is None:
            self.expected_extensions = ALLOWED_EXTENSIONS


def _normalize_label_alias(label: str) -> str:
    normalized = re.sub(r'^\s*\d+\s*[\.\-_)]\s*', '', label.lower())
    normalized = normalized.replace('-', ' ').replace('_', ' ')
    mapping = {
        'healthy': 'Healthy',
        'normal': 'Healthy',
        'healthy normal': 'Healthy',
        'variations from normal': 'Variations from Normal',
        'variation from normal': 'Variations from Normal',
        'oral potentially malignant disorders': 'Oral Potentially Malignant Disorders',
        'oral cancer': 'Oral Cancer',
        'opmd': 'Oral Potentially Malignant Disorders',
    }
    return mapping.get(normalized, label)


def load_smart_om_dataset(
    archive_path: str | Path,
    output_dir: str | Path,
) -> pd.DataFrame:
    """Extract one unannotated image per SMART-OM case and retain subject IDs for splitting."""
    import zipfile

    archive_path = Path(archive_path)
    if not archive_path.is_file():
        raise FileNotFoundError(f'SMART-OM archive not found: {archive_path}')
    output_dir = Path(output_dir)
    image_root = output_dir / 'images'
    marker = output_dir / '.smart_om_archive_size'
    archive_size = archive_path.stat().st_size
    if image_root.exists() and (
        not marker.exists() or marker.read_text(encoding='utf-8') != str(archive_size)
    ):
        raise FileExistsError(
            f'{image_root} already exists without a matching SMART-OM archive marker; '
            'move it aside before extracting a different archive.'
        )

    rows = []
    with zipfile.ZipFile(archive_path) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            member_path = Path(member.filename.replace('\\', '/'))
            if member_path.suffix.lower() not in ALLOWED_EXTENSIONS:
                continue
            parts = member.filename.replace('\\', '/').split('/')
            if not any(part.lower().lstrip('0123456789 .-_') == 'unannotated' for part in parts):
                continue

            label = next(
                (
                    normalized
                    for part in parts
                    if (normalized := _normalize_label_alias(part)) in {
                        'Healthy',
                        'Variations from Normal',
                        'Oral Potentially Malignant Disorders',
                        'Oral Cancer',
                    }
                ),
                None,
            )
            if label is None:
                continue

            filename = member_path.name
            patient_match = re.match(r'^([A-Za-z0-9]+)', member_path.stem)
            patient_id = patient_match.group(1) if patient_match else 'unknown'
            site = next(
                (
                    part
                    for part in parts
                    if part.lower().lstrip('0123456789 .-_') in {
                        'dorsal tongue',
                        'ventral tongue',
                        'left buccal mucosa',
                        'right buccal mucosa',
                        'upper lip',
                        'lower lip',
                        'upper arch',
                        'lower arch',
                    }
                ),
                'unknown_site',
            )
            destination = image_root / label / site / filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            if not destination.exists():
                with archive.open(member) as source, destination.open('wb') as target:
                    target.write(source.read())
            try:
                with Image.open(destination) as image:
                    image.verify()
            except Exception as exc:
                raise ValueError(f'Invalid SMART-OM image file: {member.filename}') from exc
            rows.append({
                'image_path': str(destination),
                'filename': filename,
                'relative_path': str(destination.relative_to(image_root)),
                'label': label,
                'patient_id': patient_id,
                'is_valid': True,
            })

    if not rows:
        raise ValueError(
            'No SMART-OM images were found under the four class folders and Unannotated paths.'
        )
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(str(archive_size), encoding='utf-8')
    return pd.DataFrame(rows).drop_duplicates('image_path').reset_index(drop=True)


def _infer_label_from_path(path: Path, class_map: dict[str, str] | None = None) -> str | None:
    parts = [part.lower() for part in path.parts]
    if class_map:
        for label, folder_name in class_map.items():
            label_lower = str(label).lower()
            folder_lower = str(folder_name).lower()
            if label_lower in parts or folder_lower in parts:
                return label
    for part in reversed(path.parts):
        normalized = part.lower().replace('-', ' ').replace('_', ' ')
        inferred = _normalize_label_alias(normalized)
        if inferred in {
            'Healthy',
            'Variations from Normal',
            'Oral Potentially Malignant Disorders',
            'Oral Cancer',
        }:
            return inferred
    return None


def discover_dataset_files(base_dir: str | Path, class_map: dict[str, str] | None = None) -> pd.DataFrame:
    root = Path(base_dir)
    if not root.exists():
        raise FileNotFoundError(f'Dataset directory not found: {root}')

    metadata = None
    for candidate in (root / 'metadata.csv', root / 'annotations.csv', root / 'SMART-OM.csv'):
        if candidate.exists():
            metadata = pd.read_csv(candidate)
            break

    rows: List[dict] = []
    for image_path in sorted(root.rglob('*')):
        if not image_path.is_file() or image_path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue
        try:
            with Image.open(image_path) as img:
                img.verify()
            label = _infer_label_from_path(image_path, class_map)
            patient_id = image_path.parent.name
            parent_label = _normalize_label_alias(patient_id)
            if parent_label in {
                'Healthy',
                'Variations from Normal',
                'Oral Potentially Malignant Disorders',
                'Oral Cancer',
            }:
                patient_id = f'image_{image_path.stem}'
            if metadata is not None:
                matches = metadata[
                    metadata.astype(str).apply(lambda row: image_path.name in row.values, axis=1)
                ]
                if not matches.empty:
                    row = matches.iloc[0]
                    for column in ('patient_id', 'subject_id', 'subject', 'patient'):
                        if column in row and pd.notna(row[column]):
                            patient_id = str(row[column])
                            break
                    for column in ('label', 'class', 'diagnosis', 'category'):
                        if column in row and pd.notna(row[column]):
                            label = _normalize_label_alias(str(row[column]))
                            break
            rows.append(
                {
                    'image_path': str(image_path),
                    'filename': image_path.name,
                    'relative_path': str(image_path.relative_to(root)),
                    'label': label or 'unknown',
                    'patient_id': str(patient_id),
                    'is_valid': True,
                }
            )
        except Exception:
            rows.append(
                {
                    'image_path': str(image_path),
                    'filename': image_path.name,
                    'relative_path': str(image_path.relative_to(root)),
                    'label': 'invalid',
                    'patient_id': image_path.parent.name,
                    'is_valid': False,
                }
            )

    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=[
            'image_path',
            'filename',
            'relative_path',
            'label',
            'patient_id',
            'is_valid',
        ])
    df['label'] = df['label'].fillna('unknown')
    return df


def split_dataset(
    df: pd.DataFrame,
    target_col: str = 'label',
    patient_col: str = 'patient_id',
    seed: int = 42,
) -> Dict[str, pd.DataFrame]:
    from sklearn.model_selection import GroupShuffleSplit, train_test_split

    if df.empty:
        return {'train': df.copy(), 'val': df.copy(), 'test': df.copy()}

    valid_df = df[df.get('is_valid', True)].copy()
    if valid_df.empty:
        return {'train': df.copy(), 'val': df.copy(), 'test': df.copy()}

    if patient_col in valid_df.columns and valid_df[patient_col].nunique() > 1:
        groups = valid_df[patient_col].astype(str).to_numpy()
        missing_groups = groups == 'unknown'
        groups[missing_groups] = [
            f'unidentified_image_{index}'
            for index in np.flatnonzero(missing_groups)
        ]
        labels = valid_df[target_col].astype(str).to_numpy()
        expected_distribution = pd.Series(labels).value_counts(normalize=True)
        expected_fractions = (0.70, 0.15, 0.15)
        best_split = None
        best_score = float('inf')
        for attempt in range(100):
            train_indices, temp_indices = next(
                GroupShuffleSplit(
                    n_splits=1,
                    test_size=0.30,
                    random_state=seed + attempt,
                ).split(valid_df, labels, groups)
            )
            val_relative, test_relative = next(
                GroupShuffleSplit(
                    n_splits=1,
                    test_size=0.50,
                    random_state=seed + 1000 + attempt,
                ).split(
                    valid_df.iloc[temp_indices],
                    labels[temp_indices],
                    groups[temp_indices],
                )
            )
            val_indices = temp_indices[val_relative]
            test_indices = temp_indices[test_relative]
            candidate_indices = (train_indices, val_indices, test_indices)
            candidate_score = 0.0
            valid_candidate = True
            for indices, expected_fraction in zip(candidate_indices, expected_fractions):
                part_labels = pd.Series(labels[indices])
                observed_distribution = part_labels.value_counts(normalize=True)
                if set(observed_distribution.index) != set(expected_distribution.index):
                    valid_candidate = False
                    break
                candidate_score += abs(len(indices) / len(valid_df) - expected_fraction)
                candidate_score += sum(
                    abs(
                        observed_distribution.get(label, 0.0)
                        - expected_distribution[label]
                    )
                    for label in expected_distribution.index
                )
            if valid_candidate and candidate_score < best_score:
                best_score = candidate_score
                best_split = candidate_indices
        if best_split is None:
            raise ValueError(
                'Could not create train/validation/test partitions with all classes '
                'represented while keeping patient groups separate.'
            )
        train_df, val_df, test_df = (
            valid_df.iloc[indices].copy() for indices in best_split
        )
    else:
        train_df, temp_df = train_test_split(valid_df, test_size=0.30, random_state=seed, stratify=valid_df[target_col])
        val_df, test_df = train_test_split(temp_df, test_size=0.50, random_state=seed, stratify=temp_df[target_col])

    return {
        'train': train_df.reset_index(drop=True),
        'val': val_df.reset_index(drop=True),
        'test': test_df.reset_index(drop=True),
    }


def sample_few_shot(train_df: pd.DataFrame, shots: int, seed: int = 42) -> pd.DataFrame:
    """Return at most K training examples per class for few-shot experiments."""
    if shots < 1:
        raise ValueError('shots must be at least 1')
    frames = []
    for _, group in train_df.groupby('label', sort=True):
        frames.append(
            group.sample(
                n=min(shots, len(group)),
                random_state=seed,
            )
        )
    if not frames:
        return train_df.iloc[0:0].copy()
    return pd.concat(frames, ignore_index=True)
