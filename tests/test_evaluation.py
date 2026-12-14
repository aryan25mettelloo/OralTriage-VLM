from src.evaluation import calculate_metrics, bootstrap_metric_summary


def test_calculate_metrics_returns_expected_shapes():
    metrics = calculate_metrics(['A', 'B', 'A'], ['A', 'B', 'B'])
    assert 'accuracy' in metrics
    assert 'macro_f1' in metrics
    assert 'confusion_matrix' in metrics
    assert metrics['accuracy'] >= 0.0


def test_bootstrap_metric_summary_returns_intervals():
    summary = bootstrap_metric_summary(
        ['A', 'A', 'B', 'B'],
        ['A', 'B', 'B', 'B'],
        ['A', 'B'],
        n_bootstraps=50,
        seed=7,
    )
    assert summary['bootstrap_samples'] == 50
    assert summary['accuracy']['lower'] <= summary['accuracy']['upper']
    assert summary['balanced_accuracy']['lower'] <= summary['balanced_accuracy']['upper']
