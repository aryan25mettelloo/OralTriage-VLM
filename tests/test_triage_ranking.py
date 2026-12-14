import numpy as np
import pandas as pd

from src.evaluation import bootstrap_metric_summary, suspicion_ranking, wrong_prediction_ranking


def _predictions():
    # Ten images: the two wrong predictions are the two least confident.
    confidence = np.linspace(0.95, 0.30, 10)
    y_true = ['Healthy'] * 10
    y_pred = ['Healthy'] * 8 + ['Oral Cancer'] * 2
    return pd.DataFrame({
        'y_true': y_true,
        'predicted_label': y_pred,
        'confidence': confidence,
        'margin': confidence - 0.2,
        'entropy': 1 - confidence,
    })


def test_wrong_predictions_are_ranked_least_confident_first():
    result = wrong_prediction_ranking(_predictions())
    assert result['wrong_count'] == 2
    # Reviewing the 10% least-confident (1 of 10 images) finds half of the errors.
    assert result['wrong_review_recall_at_10pct'] == 0.5
    assert result['signals']['low_confidence']['error_recall_at_budget']['20pct'] == 1.0
    assert result['signals']['low_confidence']['error_detection_auroc'] == 1.0
    assert result['signals']['entropy']['error_detection_auroc'] == 1.0
    assert result['accuracy_if_reviewed_images_corrected']['20pct'] == 1.0


def test_confident_errors_give_low_error_auroc():
    frame = _predictions()
    frame['confidence'] = frame['confidence'][::-1].to_numpy()
    result = wrong_prediction_ranking(frame.drop(columns=['margin', 'entropy']))
    assert result['signals']['low_confidence']['error_detection_auroc'] == 0.0
    assert result['wrong_review_recall_at_10pct'] == 0.0
    assert set(result['signals']) == {'low_confidence'}


def test_suspicion_ranking_uses_suspicious_class_scores():
    frame = pd.DataFrame({
        'y_true': ['Healthy', 'Healthy', 'Oral Cancer', 'Oral Potentially Malignant Disorders'],
        'predicted_label': ['Healthy'] * 4,  # every argmax prediction is "Healthy" ...
        'score::Oral Cancer': [0.01, 0.02, 0.30, 0.10],  # ... but suspicious scores still rank well
        'score::Oral Potentially Malignant Disorders': [0.01, 0.02, 0.10, 0.30],
    })
    result = suspicion_ranking(frame)
    assert result['suspicious']['auroc'] == 1.0
    assert result['oral_cancer']['positives'] == 1


def test_patient_bootstrap_runs():
    y_true = ['A', 'A', 'B', 'B', 'A', 'B']
    y_pred = ['A', 'B', 'B', 'B', 'A', 'A']
    summary = bootstrap_metric_summary(y_true, y_pred, ['A', 'B'], 50, 0, groups=[1, 1, 2, 2, 3, 3])
    assert summary['bootstrap_samples'] == 50
    assert 0.0 <= summary['balanced_accuracy']['lower'] <= summary['balanced_accuracy']['upper'] <= 1.0
