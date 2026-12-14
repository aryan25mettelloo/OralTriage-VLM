from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image


def mask_iou(prediction: np.ndarray, ground_truth: np.ndarray) -> float:
    prediction = np.asarray(prediction, dtype=bool)
    ground_truth = np.asarray(ground_truth, dtype=bool)
    if prediction.shape != ground_truth.shape:
        raise ValueError("Prediction and ground-truth masks must have identical shapes.")
    union = np.logical_or(prediction, ground_truth).sum()
    if union == 0:
        return 1.0
    return float(np.logical_and(prediction, ground_truth).sum() / union)


def mask_dice(prediction: np.ndarray, ground_truth: np.ndarray) -> float:
    prediction = np.asarray(prediction, dtype=bool)
    ground_truth = np.asarray(ground_truth, dtype=bool)
    if prediction.shape != ground_truth.shape:
        raise ValueError("Prediction and ground-truth masks must have identical shapes.")
    denominator = prediction.sum() + ground_truth.sum()
    if denominator == 0:
        return 1.0
    return float(2 * np.logical_and(prediction, ground_truth).sum() / denominator)


class GroundingDINOSAMLocalizer:
    """Optional text-to-box-to-mask localisation for datasets with lesion annotations."""

    def __init__(
        self,
        text_prompt: str = "oral lesion",
        device: str = "auto",
        box_threshold: float = 0.25,
        text_threshold: float = 0.25,
        sam_checkpoint: str | None = None,
    ) -> None:
        self.text_prompt = text_prompt
        self.device = (
            "cuda"
            if device == "auto" and torch.cuda.is_available()
            else "cpu"
        ) if device == "auto" else device
        self.box_threshold = box_threshold
        self.text_threshold = text_threshold
        self.sam_checkpoint = sam_checkpoint
        self.detector = None
        self.detector_processor = None
        self.sam = None
        self.sam_predictor = None

    def load(self) -> None:
        try:
            from transformers import (
                AutoModelForZeroShotObjectDetection,
                AutoProcessor,
            )

            model_name = "IDEA-Research/grounding-dino-tiny"
            self.detector_processor = AutoProcessor.from_pretrained(model_name)
            self.detector = AutoModelForZeroShotObjectDetection.from_pretrained(
                model_name
            ).to(self.device)
            self.detector.eval()
        except Exception as exc:
            raise RuntimeError("Grounding DINO dependencies or checkpoint unavailable.") from exc

        try:
            from segment_anything import SamPredictor, sam_model_registry

            if not self.sam_checkpoint:
                raise RuntimeError(
                    "A SAM checkpoint is required for segmentation."
                )
            sam = sam_model_registry["vit_h"](checkpoint=self.sam_checkpoint)
            self.sam = sam.to(self.device)
            self.sam_predictor = SamPredictor(sam)
        except Exception as exc:
            raise RuntimeError(
                "SAM package/checkpoint unavailable. Install segment-anything "
                "and provide a valid sam_vit_h_4b8939.pth checkpoint."
            ) from exc

    def predict(self, image_path: str | Path) -> dict[str, Any]:
        if self.detector is None or self.sam_predictor is None:
            self.load()

        image = Image.open(image_path).convert("RGB")
        inputs = self.detector_processor(
            images=image,
            text=self.text_prompt,
            return_tensors="pt",
        )
        inputs = {key: value.to(self.device) for key, value in inputs.items()}
        with torch.no_grad():
            outputs = self.detector(**inputs)

        results = self.detector_processor.post_process_grounded_object_detection(
            outputs,
            inputs["input_ids"],
            threshold=self.box_threshold,
            text_threshold=self.text_threshold,
            target_sizes=[image.size[::-1]],
        )[0]

        boxes = results["boxes"].detach().cpu().numpy()
        scores = results["scores"].detach().cpu().numpy()
        rgb = np.asarray(image)
        self.sam_predictor.set_image(rgb)

        masks = []
        mask_scores = []
        if len(boxes):
            candidate_masks = []
            candidate_scores = []
            for box in boxes:
                mask, score, _ = self.sam_predictor.predict(
                    point_coords=None,
                    point_labels=None,
                    box=box,
                    multimask_output=True,
                )
                best = int(np.asarray(score).argmax())
                candidate_masks.append(mask[best])
                candidate_scores.append(float(np.asarray(score)[best]))
            masks = np.asarray(candidate_masks)
            mask_scores = candidate_scores

        return {
            "boxes": boxes.tolist(),
            "detection_scores": scores.tolist(),
            "masks": masks,
            "mask_scores": mask_scores,
        }
