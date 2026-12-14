from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def plot_confusion_matrix(cm: np.ndarray, labels: list[str], save_path: str | Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 6))
    image = ax.imshow(cm, cmap='Blues')
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            value = cm[i, j]
            ax.text(j, i, int(value), ha='center', va='center', color='black' if value < cm.max() / 2 else 'white')
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30, ha='right')
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels)
    ax.set_xlabel('Predicted label')
    ax.set_ylabel('True label')
    ax.set_title('Confusion Matrix')
    fig.colorbar(image, ax=ax)
    fig.tight_layout()
    fig.savefig(save_path, dpi=300)
    plt.close(fig)


def plot_review_curves(curves: dict[str, dict], save_path: str | Path, title: str, ylabel: str) -> None:
    """Recall of flagged images (errors or suspicious cases) vs. fraction of images reviewed."""
    fig, ax = plt.subplots(figsize=(7, 5.5))
    ax.plot([0, 1], [0, 1], linestyle='--', color='grey', linewidth=1, label='Random order')
    # Colour = model family, line style = prompt strategy / probe, so lines stay distinguishable.
    styles = {'class_names': ':', 'descriptive_ensemble': '--', 'llm_reviewed': '-.', 'linear_probe': '-'}
    colours = {'clip': '#4C72B0', 'biomedclip': '#C44E52'}
    for name, curve in curves.items():
        model = 'biomedclip' if name.startswith('biomedclip') else 'clip'
        style = next((value for key, value in styles.items() if key in name), '-')
        width = 2.4 if 'linear_probe' in name else 1.6
        ax.plot(curve['fraction_reviewed'], curve['recall'], linestyle=style, linewidth=width,
                color=colours.get(model), label=name)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.01)
    ax.set_xlabel('Fraction of images reviewed (ranked queue)')
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7, loc='lower right')
    fig.tight_layout()
    fig.savefig(save_path, dpi=200)
    plt.close(fig)


def plot_metric_comparison(rows: list[dict], save_path: str | Path, metric: str = 'balanced_accuracy',
                           chance: float | None = None) -> None:
    """Horizontal bar chart of a metric with bootstrap 95% intervals."""
    rows = sorted(rows, key=lambda row: row['estimate'])
    fig, ax = plt.subplots(figsize=(8, 0.38 * len(rows) + 1.5))
    positions = np.arange(len(rows))
    estimates = np.array([row['estimate'] for row in rows])
    lower = estimates - np.array([row.get('lower', row['estimate']) for row in rows])
    upper = np.array([row.get('upper', row['estimate']) for row in rows]) - estimates
    colors = ['#4C72B0' if row['family'] == 'zero-shot' else '#DD8452' for row in rows]
    ax.barh(positions, estimates, xerr=[lower, upper], color=colors, capsize=3)
    ax.set_yticks(positions)
    ax.set_yticklabels([row['name'] for row in rows], fontsize=8)
    if chance is not None:
        ax.axvline(chance, color='grey', linestyle='--', linewidth=1)
        ax.text(chance, len(rows) - 0.4, ' chance', color='grey', fontsize=8)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color='#4C72B0', label='zero-shot (no labels)'),
                       Patch(color='#DD8452', label='supervised / few-shot')],
              loc='lower right', fontsize=8)
    ax.set_xlabel(metric.replace('_', ' ') + ' (95% patient-bootstrap CI)')
    ax.set_xlim(0, 1)
    ax.grid(axis='x', alpha=0.3)
    fig.tight_layout()
    fig.savefig(save_path, dpi=200)
    plt.close(fig)
