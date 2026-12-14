from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)


def calculate_metrics(y_true, y_pred, labels=None):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    labels = labels or sorted(set(y_true.tolist()) | set(y_pred.tolist()))

    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average=None, zero_division=0
    )
    per_class = {
        label: {
            'precision': float(p),
            'recall': float(r),
            'f1': float(f),
        }
        for label, p, r, f in zip(labels, precision, recall, f1)
    }

    metrics = {
        'accuracy': float(accuracy_score(y_true, y_pred)),
        'balanced_accuracy': float(balanced_accuracy_score(y_true, y_pred, adjusted=False)),
        'macro_precision': float(precision_recall_fscore_support(y_true, y_pred, labels=labels, average='macro', zero_division=0)[0]),
        'macro_recall': float(precision_recall_fscore_support(y_true, y_pred, labels=labels, average='macro', zero_division=0)[1]),
        'macro_f1': float(f1_score(y_true, y_pred, labels=labels, average='macro', zero_division=0)),
        'weighted_f1': float(f1_score(y_true, y_pred, labels=labels, average='weighted', zero_division=0)),
        'per_class': per_class,
        'confusion_matrix': confusion_matrix(y_true, y_pred, labels=labels).tolist(),
    }
    return metrics


def save_prediction_csv(df: pd.DataFrame, output_path: str | Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)


def calculate_multiclass_auroc(y_true, probability_matrix, labels):
    """Macro one-vs-rest AUROC; classes absent from ``y_true`` are skipped."""
    y_true = np.asarray(y_true)
    probability_matrix = np.asarray(probability_matrix)
    labels = list(labels)
    if probability_matrix.shape[1] != len(labels):
        return None
    scores = []
    for column, label in enumerate(labels):
        positives = y_true == label
        if positives.all() or not positives.any():
            continue
        scores.append(roc_auc_score(positives, probability_matrix[:, column]))
    return float(np.mean(scores)) if scores else None


REVIEW_BUDGETS = (0.05, 0.10, 0.20, 0.30)
UNCERTAINTY_SIGNALS = {
    # Higher value = more uncertain = review first.
    'low_confidence': lambda frame: -frame['confidence'].to_numpy(dtype=float),
    'low_margin': lambda frame: -frame['margin'].to_numpy(dtype=float),
    'entropy': lambda frame: frame['entropy'].to_numpy(dtype=float),
}


def _recall_at_budgets(flags: np.ndarray, priority: np.ndarray, budgets=REVIEW_BUDGETS) -> dict:
    """Share of flagged items found when reviewing the top ``budget`` fraction by priority."""
    order = np.argsort(-priority, kind='stable')
    cumulative = np.cumsum(flags[order])
    total = max(int(flags.sum()), 1)
    n = len(flags)
    result = {}
    for budget in budgets:
        k = max(int(np.ceil(budget * n)), 1)
        result[f'{int(round(budget * 100))}pct'] = float(cumulative[k - 1] / total)
    return result


def _curve(flags: np.ndarray, priority: np.ndarray, points: int = 101) -> dict:
    order = np.argsort(-priority, kind='stable')
    cumulative = np.concatenate([[0], np.cumsum(flags[order])]) / max(int(flags.sum()), 1)
    fractions = np.linspace(0, 1, points)
    indices = np.round(fractions * len(flags)).astype(int)
    return {'fraction_reviewed': fractions.round(4).tolist(), 'recall': cumulative[indices].round(4).tolist()}


def _safe_auroc(flags: np.ndarray, scores: np.ndarray):
    if flags.all() or not flags.any():
        return None
    return float(roc_auc_score(flags, scores))


def wrong_prediction_ranking(predictions: pd.DataFrame, confidence_col: str = 'confidence') -> dict:
    """Do uncertainty scores put the model's *wrong* predictions at the front of the review queue?

    Images are ordered from least to most confident, which is how an expert-in-the-loop tool
    would queue them. A useful signal finds far more errors in the first 10% than the 10% a
    random order would find. ``error_detection_auroc`` is 0.5 for a useless signal.
    """
    required = {'y_true', 'predicted_label', confidence_col}
    if not required.issubset(predictions.columns):
        return {}
    frame = predictions.reset_index(drop=True)
    is_wrong = (frame['y_true'].astype(str) != frame['predicted_label'].astype(str)).to_numpy()
    if confidence_col != 'confidence':
        frame = frame.assign(confidence=frame[confidence_col])
    signal_columns = {'low_confidence': 'confidence', 'low_margin': 'margin', 'entropy': 'entropy'}
    signals = {
        name: fn(frame) for name, fn in UNCERTAINTY_SIGNALS.items()
        if signal_columns[name] in frame.columns
    }
    per_signal = {}
    for name, priority in signals.items():
        per_signal[name] = {
            'error_detection_auroc': _safe_auroc(is_wrong, priority),
            'error_recall_at_budget': _recall_at_budgets(is_wrong, priority),
        }
    primary = signals['low_confidence']
    budget_recall = per_signal['low_confidence']['error_recall_at_budget']
    n = len(frame)
    accuracy_after_review = {}
    for budget in REVIEW_BUDGETS:
        key = f'{int(round(budget * 100))}pct'
        k = max(int(np.ceil(budget * n)), 1)
        reviewed = np.argsort(-primary, kind='stable')[:k]
        residual_wrong = is_wrong.sum() - is_wrong[reviewed].sum()
        accuracy_after_review[key] = float(1 - residual_wrong / max(n, 1))
    return {
        'n_images': int(n),
        'wrong_count': int(is_wrong.sum()),
        'error_rate': float(is_wrong.mean()) if n else 0.0,
        # Kept for the report/presentation scripts; now a true 10%-of-images budget,
        # ranked least-confident first.
        'wrong_review_recall_at_10pct': budget_recall['10pct'],
        'random_review_recall_at_10pct': 0.10,
        'signals': per_signal,
        'accuracy_if_reviewed_images_corrected': accuracy_after_review,
        'curve_low_confidence': _curve(is_wrong, primary),
    }


SUSPICIOUS_LABELS = ('Oral Potentially Malignant Disorders', 'Oral Cancer')


def suspicion_ranking(predictions: pd.DataFrame, suspicious_labels=SUSPICIOUS_LABELS) -> dict:
    """Rank images by the combined score of the suspicious classes (OPMD + cancer).

    For triage, the clinically important question is not "is the 4-way label right?" but
    "do OPMD and cancer images reach the expert first?". This needs no correct argmax: an image
    can be misclassified yet still be ranked high because its suspicious-class scores are high.
    """
    columns = [f'score::{label}' for label in suspicious_labels if f'score::{label}' in predictions.columns]
    if not columns or 'y_true' not in predictions.columns:
        return {}
    y_true = predictions['y_true'].astype(str).to_numpy()
    priority = predictions[columns].sum(axis=1).to_numpy(dtype=float)
    result = {}
    groups = {'suspicious': list(suspicious_labels)}
    if 'Oral Cancer' in suspicious_labels:
        groups['oral_cancer'] = ['Oral Cancer']
    for name, members in groups.items():
        flags = np.isin(y_true, members)
        if not flags.any():
            continue
        result[name] = {
            'positives': int(flags.sum()),
            'auroc': _safe_auroc(flags, priority),
            'recall_at_budget': _recall_at_budgets(flags, priority),
            'curve': _curve(flags, priority),
        }
    return result


def bootstrap_metric_summary(
    y_true,
    y_pred,
    labels,
    n_bootstraps: int = 1000,
    seed: int = 42,
    groups=None,
) -> dict:
    """Estimate confidence intervals without implying a calibrated probability.

    With ``groups`` (patient IDs), whole patients are resampled, which respects the fact that
    images of the same patient are correlated. Without it, images are resampled within class.
    """
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    if len(y_true) == 0 or len(y_true) != len(y_pred):
        return {}

    rng = np.random.default_rng(seed)
    if groups is not None:
        groups = np.asarray(groups).astype(str)
        unique_groups, group_codes = np.unique(groups, return_inverse=True)
        members = [np.flatnonzero(group_codes == code) for code in range(len(unique_groups))]

        def draw():
            picked = rng.integers(0, len(members), size=len(members))
            return np.concatenate([members[code] for code in picked])
    else:
        class_indices = [np.flatnonzero(y_true == label) for label in np.unique(y_true)]

        def draw():
            return np.concatenate([
                rng.choice(indices, size=len(indices), replace=True) for indices in class_indices
            ])

    accuracies = []
    balanced_accuracies = []
    macro_f1 = []
    for _ in range(n_bootstraps):
        indices = draw()
        sample_true = y_true[indices]
        sample_pred = y_pred[indices]
        accuracies.append(float(accuracy_score(sample_true, sample_pred)))
        balanced_accuracies.append(
            float(balanced_accuracy_score(sample_true, sample_pred, adjusted=False))
        )
        macro_f1.append(
            float(f1_score(sample_true, sample_pred, labels=labels, average='macro', zero_division=0))
        )

    def interval(values: list[float]) -> dict:
        if not values:
            return {'estimate': 0.0, 'lower': 0.0, 'upper': 0.0}
        return {
            'estimate': float(np.mean(values)),
            'lower': float(np.percentile(values, 2.5)),
            'upper': float(np.percentile(values, 97.5)),
        }

    return {
        'bootstrap_samples': len(accuracies),
        'accuracy': interval(accuracies),
        'balanced_accuracy': interval(balanced_accuracies),
        'macro_f1': interval(macro_f1),
    }
