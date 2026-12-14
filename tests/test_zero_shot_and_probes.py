import numpy as np

from src.supervised_baseline import out_of_fold_few_shot, out_of_fold_probe, patient_grouped_folds
from src.zero_shot import label_free_prior_correction, probabilities_to_frame, softmax


def test_prior_correction_removes_constant_class_bias():
    rng = np.random.default_rng(0)
    informative = rng.normal(size=(200, 3))
    biased = informative + np.array([5.0, 0.0, 0.0])  # class 0 always wins before correction
    assert (biased.argmax(1) == 0).mean() > 0.95
    corrected = label_free_prior_correction(biased)
    assert np.array_equal(corrected.argmax(1), (informative - informative.mean(0)).argmax(1))


def test_probabilities_to_frame_columns():
    probs = softmax(np.array([[2.0, 1.0], [0.0, 3.0]]))
    frame = probabilities_to_frame(['a', 'b'], ['X', 'Y'], probs, y_true=['X', 'X'])
    assert frame['predicted_label'].tolist() == ['X', 'Y']
    assert {'score::X', 'score::Y', 'confidence', 'margin', 'entropy', 'y_true'} <= set(frame.columns)


def _toy_data():
    rng = np.random.default_rng(1)
    labels = np.repeat(['A', 'B', 'C'], 40)
    groups = np.repeat(np.arange(60), 2)  # two images per patient
    centres = {'A': 0, 'B': 3, 'C': 6}
    features = np.stack([rng.normal(centres[label], 1.0, size=8) for label in labels])
    return features, labels, groups


def test_patient_grouped_folds_do_not_share_patients():
    _, labels, groups = _toy_data()
    for train, test in patient_grouped_folds(labels, groups, n_splits=5, seed=0):
        assert not set(groups[train]) & set(groups[test])


def test_out_of_fold_probe_learns_and_covers_every_image():
    features, labels, groups = _toy_data()
    probs, chosen_c = out_of_fold_probe(features, labels, groups, ['A', 'B', 'C'], n_splits=5, seed=0)
    assert probs.shape == (120, 3)
    assert np.allclose(probs.sum(1), 1.0)
    assert (np.array(['A', 'B', 'C'])[probs.argmax(1)] == labels).mean() > 0.9
    assert len(chosen_c) == 5


def test_few_shot_yields_one_matrix_per_repeat():
    features, labels, groups = _toy_data()
    runs = list(out_of_fold_few_shot(features, labels, groups, ['A', 'B', 'C'], shots=2, repeats=3,
                                     n_splits=5, seed=0))
    assert len(runs) == 3
    assert all(run.shape == (120, 3) for run in runs)
