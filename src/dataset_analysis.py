from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd


def analyze_dataset(df: pd.DataFrame, output_dir: str | Path, class_order: list[str] | None = None) -> dict:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if df.empty:
        summary = pd.DataFrame(columns=['label', 'count'])
    else:
        labels = df['label'].dropna().tolist() if 'label' in df.columns else []
        class_order = class_order or sorted(set(labels))
        summary = pd.Series(labels).value_counts().reindex(class_order, fill_value=0).reset_index()
        summary.columns = ['label', 'count']

    summary_path = output_dir / 'dataset_summary.csv'
    summary.to_csv(summary_path, index=False)

    invalid_rows = df[df['label'] == 'invalid'] if 'label' in df.columns else pd.DataFrame()
    invalid_path = output_dir / 'invalid_images.csv'
    if not invalid_rows.empty:
        invalid_rows.to_csv(invalid_path, index=False)

    fig, ax = plt.subplots(figsize=(8, 5))
    if summary.empty:
        ax.text(0.5, 0.5, 'No valid labels available', ha='center', va='center')
        ax.set_axis_off()
    else:
        ax.bar(summary['label'], summary['count'])
        ax.set_title('Dataset Class Distribution')
        ax.set_xlabel('Class')
        ax.set_ylabel('Image Count')
    fig.tight_layout()
    fig.savefig(output_dir / 'class_distribution.png', dpi=300)
    plt.close(fig)

    return {'summary': summary, 'summary_path': summary_path, 'invalid_path': invalid_path}
