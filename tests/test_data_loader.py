from io import BytesIO
from pathlib import Path

import pandas as pd
import zipfile
from PIL import Image

from src.bangladesh_loader import load_bangladesh_dataset
from src.data_loader import (
    discover_dataset_files,
    load_smart_om_dataset,
    sample_few_shot,
    split_dataset,
)
from src.sri_lankan_loader import ingest_sri_lankan_dataset


def test_discover_dataset_files_handles_missing_directory(tmp_path):
    missing_dir = tmp_path / 'missing'
    try:
        discover_dataset_files(missing_dir)
    except FileNotFoundError:
        pass
    else:
        raise AssertionError('Expected FileNotFoundError for missing dataset root')


def test_discover_dataset_files_returns_dataframe_for_images(tmp_path):
    images_dir = tmp_path / 'Healthy'
    images_dir.mkdir(parents=True)
    image_path = images_dir / 'sample.png'
    image_path.write_bytes(b'not-a-real-image')

    df = discover_dataset_files(tmp_path)
    assert isinstance(df, pd.DataFrame)
    assert 'image_path' in df.columns


def test_sri_lankan_ingest_maps_labels_and_extracts_images(tmp_path):
    source = tmp_path / 'source'
    source.mkdir()
    archive_images = tmp_path / 'archive-images'
    archive_images.mkdir()
    image_path = archive_images / 'oral_001.jpg'
    Image.new('RGB', (32, 32), 'white').save(image_path)
    zip_path = source / 'Images.zip'
    with zipfile.ZipFile(zip_path, 'w') as archive:
        archive.write(image_path, arcname='oral_001.jpg')
    pd.DataFrame({
        'image_id': ['oral_001.jpg'],
        'category': ['Benign'],
        'patient_id': ['patient_001'],
    }).to_csv(source / 'Imagewise_data.csv', index=False)

    frame = ingest_sri_lankan_dataset(source, tmp_path / 'images')
    assert len(frame) == 1
    assert frame.iloc[0]['label'] == 'Variations from Normal'
    assert frame.iloc[0]['patient_id'] == 'patient_001'


def test_bangladesh_loader_keeps_binary_labels_and_site(tmp_path):
    archive_path = tmp_path / 'Dataset 1.zip'
    image = tmp_path / 'cancer.jpg'
    Image.new('RGB', (32, 32), 'white').save(image)
    with zipfile.ZipFile(archive_path, 'w') as archive:
        archive.write(image, 'Dataset/Mitford Hospital/Cancer/cancer_1.jpg')
        archive.write(image, 'Dataset/Mitford Hospital/Non_Cancer/non_cancer_1.jpg')

    frame = load_bangladesh_dataset(archive_path, tmp_path / 'extracted')
    assert set(frame['label']) == {'Cancer', 'Non-Cancer'}
    assert set(frame['institution']) == {'Mitford Hospital'}
    assert frame['patient_id'].eq('unknown').all()


def test_sample_few_shot_limits_each_class():
    frame = pd.DataFrame({
        'image_path': [f'{index}.jpg' for index in range(6)],
        'label': ['A'] * 3 + ['B'] * 3,
    })
    sampled = sample_few_shot(frame, shots=2, seed=42)
    assert len(sampled) == 4
    assert sampled.groupby('label').size().to_dict() == {'A': 2, 'B': 2}


def test_smart_om_loader_selects_unannotated_images_and_subject_ids(tmp_path):
    archive_path = tmp_path / 'SMART-OM.zip'
    image_buffer = BytesIO()
    Image.new('RGB', (8, 8), 'white').save(image_buffer, format='JPEG')
    with zipfile.ZipFile(archive_path, 'w') as archive:
        for folder, filename in (
            ('01. Normal', 'P001_R_DT.JPG'),
            ('02. Variation from normal', 'P002_R_VT.JPG'),
            ('03. OPMD', 'P003_W_LB.JPG'),
            ('04. Oral Cancer', 'P004_W_RB.JPG'),
        ):
            archive.writestr(
                f'SMART-OM/{folder}/01. Unannotated/01. Dorsal tongue/{filename}',
                image_buffer.getvalue(),
            )
            archive.writestr(
                f'SMART-OM/{folder}/04. Lesion annotation/{filename}',
                b'duplicate-annotation-version',
            )

    frame = load_smart_om_dataset(archive_path, tmp_path / 'processed')
    assert set(frame['label']) == {
        'Healthy',
        'Variations from Normal',
        'Oral Potentially Malignant Disorders',
        'Oral Cancer',
    }
    assert len(frame) == 4
    assert set(frame['patient_id']) == {'P001', 'P002', 'P003', 'P004'}


def test_split_dataset_keeps_patient_groups_separate():
    rows = []
    for label in ('A', 'B'):
        for patient_index in range(10):
            for image_index in range(2):
                rows.append({
                    'image_path': f'{label}_{patient_index}_{image_index}.jpg',
                    'label': label,
                    'patient_id': f'{label}_patient_{patient_index}',
                    'is_valid': True,
                })
    splits = split_dataset(pd.DataFrame(rows), seed=12)
    patient_sets = {
        name: set(part['patient_id'])
        for name, part in splits.items()
    }
    assert not patient_sets['train'] & patient_sets['val']
    assert not patient_sets['train'] & patient_sets['test']
    assert not patient_sets['val'] & patient_sets['test']
