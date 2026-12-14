from __future__ import annotations

from pathlib import Path

import pandas as pd
from PIL import Image


def load_image(path: str | Path):
    return Image.open(path).convert('RGB')


def image_size(path: str | Path):
    with Image.open(path) as img:
        return img.size


def validate_image(path: str | Path) -> tuple[bool, str]:
    try:
        with Image.open(path) as img:
            img.verify()
        return True, 'ok'
    except Exception as exc:
        return False, str(exc)


def build_dataset_summary(df: pd.DataFrame, output_path: str | Path | None = None) -> pd.DataFrame:
    if df.empty:
        summary = pd.DataFrame(columns=['label', 'count'])
    else:
        summary = df.groupby('label', dropna=False).size().reset_index(name='count')
    if output_path is not None:
        summary.to_csv(output_path, index=False)
    return summary
