import numpy as np

from src.localization import mask_dice, mask_iou


def test_mask_iou_and_dice_for_exact_masks():
    ground_truth = np.array([[1, 1], [0, 0]], dtype=bool)
    prediction = ground_truth.copy()
    assert mask_iou(prediction, ground_truth) == 1.0
    assert mask_dice(prediction, ground_truth) == 1.0


def test_mask_iou_and_dice_penalize_mismatch():
    ground_truth = np.array([[1, 1], [0, 0]], dtype=bool)
    prediction = np.array([[1, 0], [0, 1]], dtype=bool)
    assert abs(mask_iou(prediction, ground_truth) - (1 / 3)) < 1e-12
    assert abs(mask_dice(prediction, ground_truth) - 0.5) < 1e-12
