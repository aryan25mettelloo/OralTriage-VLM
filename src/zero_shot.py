"""Zero-shot classification from cached embeddings.

``label_free_prior_correction`` addresses the dominant failure mode in the raw zero-shot results:
CLIP-style models have a strong, prompt-dependent bias towards one class (e.g. 96% of images
predicted "Healthy" with descriptive prompts). Subtracting each class's mean logit over the
*unlabelled* image pool removes that bias. It uses no labels, so it remains zero-shot; it does
assume that the unlabelled pool is available at once, which is true when an annotation project
starts with a batch of unannotated photographs.
"""
from __future__ import annotations

from typing import Dict, Sequence

import numpy as np
import pandas as pd

from src.features import EmbeddingBackend


def class_text_embeddings(backend: EmbeddingBackend, class_prompts: Dict[str, Sequence[str]]) -> np.ndarray:
    """Average the normalised embeddings of each class's prompt ensemble (one row per class)."""
    rows = []
    for prompts in class_prompts.values():
        prompts = [prompts] if isinstance(prompts, str) else list(prompts)
        embeddings = backend.encode_texts(prompts)
        mean = embeddings.mean(axis=0)
        rows.append(mean / np.linalg.norm(mean))
    return np.vstack(rows).astype(np.float32)


def zero_shot_logits(image_features: np.ndarray, text_features: np.ndarray, logit_scale: float = 100.0) -> np.ndarray:
    return logit_scale * image_features @ text_features.T


def label_free_prior_correction(logits: np.ndarray) -> np.ndarray:
    """Centre each class's logits on the unlabelled pool (no labels used)."""
    return logits - logits.mean(axis=0, keepdims=True)


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=1, keepdims=True)


def probabilities_to_frame(
    image_paths: Sequence[str],
    labels: Sequence[str],
    probabilities: np.ndarray,
    y_true: Sequence[str] | None = None,
) -> pd.DataFrame:
    """One row per image with prediction, uncertainty signals and per-class scores."""
    labels = list(labels)
    predicted_index = probabilities.argmax(axis=1)
    sorted_probs = np.sort(probabilities, axis=1)
    entropy = -(probabilities * np.log(np.clip(probabilities, 1e-12, 1.0))).sum(axis=1)
    frame = pd.DataFrame({
        'image_path': [str(path) for path in image_paths],
        'predicted_label': [labels[index] for index in predicted_index],
        'confidence': sorted_probs[:, -1],
        'margin': sorted_probs[:, -1] - sorted_probs[:, -2] if len(labels) > 1 else 1.0,
        'entropy': entropy,
    })
    for column, label in enumerate(labels):
        frame[f'score::{label}'] = probabilities[:, column]
    if y_true is not None:
        frame.insert(1, 'y_true', list(y_true))
    return frame
