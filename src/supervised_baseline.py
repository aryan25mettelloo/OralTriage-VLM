from __future__ import annotations

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from PIL import Image
from sklearn.linear_model import LogisticRegression
from transformers import CLIPModel, CLIPProcessor


class CLIPLinearProbe:
    """Frozen CLIP image features followed by a multinomial linear classifier."""

    def __init__(self, model_name: str = 'openai/clip-vit-base-patch32', device: str = 'cpu') -> None:
        self.model_name = model_name
        self.device = device
        self.model = None
        self.processor = None
        self.classifier = None

    def fit(self, train_df: pd.DataFrame, val_df: pd.DataFrame | None = None) -> None:
        self.processor = CLIPProcessor.from_pretrained(self.model_name)
        self.model = CLIPModel.from_pretrained(self.model_name).to(self.device)
        self.model.eval()
        features = self._extract_features(train_df)
        self.classifier = LogisticRegression(
            max_iter=2000,
            class_weight='balanced',
            random_state=42,
        )
        self.classifier.fit(features, train_df['label'].astype(str).to_numpy())

    def _extract_features(self, df: pd.DataFrame) -> np.ndarray:
        batches = []
        with torch.no_grad():
            for image_path in df['image_path'].tolist():
                image = Image.open(image_path).convert('RGB')
                inputs = self.processor(images=image, return_tensors='pt')
                inputs = {key: value.to(self.device) for key, value in inputs.items()}
                features = self.model.get_image_features(**inputs)
                if hasattr(features, 'pooler_output'):
                    features = features.pooler_output
                elif isinstance(features, (tuple, list)):
                    features = features[0]
                features = F.normalize(features, dim=-1)
                batches.append(features.cpu().numpy())
        return np.vstack(batches)

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        if self.classifier is None:
            raise RuntimeError('Model must be fit before prediction.')
        return self.classifier.predict(self._extract_features(df))

    def predict_proba(self, df: pd.DataFrame) -> np.ndarray:
        if self.classifier is None:
            raise RuntimeError('Model must be fit before prediction.')
        return self.classifier.predict_proba(self._extract_features(df))

    def predict_with_uncertainty(self, df: pd.DataFrame) -> pd.DataFrame:
        if self.classifier is None:
            raise RuntimeError('Model must be fit before prediction.')
        features = self._extract_features(df)
        probabilities = self.classifier.predict_proba(features)
        predicted_indices = probabilities.argmax(axis=1)
        entropy = -(probabilities * np.log(np.clip(probabilities, 1e-12, 1.0))).sum(axis=1)
        top_two = np.sort(probabilities, axis=1)[:, -2:]
        margin = top_two[:, -1] - top_two[:, -2] if top_two.shape[1] > 1 else np.ones(len(probabilities))
        classes = self.classifier.classes_
        return pd.DataFrame({
            'predicted_label': [classes[index] for index in predicted_indices],
            'confidence': probabilities.max(axis=1),
            'entropy': entropy,
            'margin': margin,
        })


# ---------------------------------------------------------------------------
# Feature-based probes with patient-grouped cross-validation
# ---------------------------------------------------------------------------
# With only ~3 oral-cancer images in a single 15% test split, per-class recall for cancer can
# only take the values 0/33/67/100%. Out-of-fold (OOF) prediction over patient-grouped folds
# gives every image, including all oral-cancer images, a prediction from a model that never
# saw that patient, so zero-shot and supervised methods are compared on the same full set.

DEFAULT_C_GRID = (0.01, 0.1, 1.0, 10.0, 100.0)


def patient_grouped_folds(labels, groups, n_splits: int = 5, seed: int = 42):
    from sklearn.model_selection import StratifiedGroupKFold

    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    return list(splitter.split(np.zeros(len(labels)), labels, groups))


def _fit_logistic(features, labels, groups=None, c_grid=DEFAULT_C_GRID, seed: int = 42):
    """Balanced multinomial logistic regression; C picked by inner patient-grouped CV.

    Without groups (few-shot: too few images to tune), a fixed C=10 is used.
    """
    from sklearn.metrics import balanced_accuracy_score

    def make(c):
        return LogisticRegression(C=c, class_weight='balanced', max_iter=5000, random_state=seed)

    labels = np.asarray(labels)
    smallest_class = int(pd.Series(labels).value_counts().min())
    best_c = 10.0
    if groups is not None and smallest_class >= 3:
        inner_folds = patient_grouped_folds(labels, groups, n_splits=3, seed=seed)
        scores = []
        for c in c_grid:
            fold_scores = [
                balanced_accuracy_score(labels[test], make(c).fit(features[train], labels[train]).predict(features[test]))
                for train, test in inner_folds
            ]
            scores.append(np.mean(fold_scores))
        best_c = float(c_grid[int(np.argmax(scores))])
    model = make(best_c).fit(features, labels)
    model.chosen_c_ = best_c
    return model


def out_of_fold_probe(features, labels, groups, class_order, n_splits: int = 5, seed: int = 42):
    """Return (probabilities aligned with ``class_order``, chosen C per fold)."""
    labels = np.asarray(labels)
    groups = np.asarray(groups)
    probabilities = np.zeros((len(labels), len(class_order)), dtype=float)
    chosen_c = []
    for train_index, test_index in patient_grouped_folds(labels, groups, n_splits, seed):
        model = _fit_logistic(features[train_index], labels[train_index], groups[train_index], seed=seed)
        chosen_c.append(model.chosen_c_)
        fold_probs = model.predict_proba(features[test_index])
        for column, label in enumerate(model.classes_):
            probabilities[test_index, class_order.index(label)] = fold_probs[:, column]
    return probabilities, chosen_c


def out_of_fold_few_shot(features, labels, groups, class_order, shots: int, repeats: int = 10,
                         n_splits: int = 5, seed: int = 42):
    """K labelled images per class, drawn from each training fold; repeated with new draws.

    Yields one OOF probability matrix per repeat so that variance across draws can be reported.
    """
    labels = np.asarray(labels)
    groups = np.asarray(groups)
    folds = patient_grouped_folds(labels, groups, n_splits, seed)
    for repeat in range(repeats):
        rng = np.random.default_rng(seed + 1000 * shots + repeat)
        probabilities = np.zeros((len(labels), len(class_order)), dtype=float)
        for train_index, test_index in folds:
            chosen = np.concatenate([
                rng.choice(train_index[labels[train_index] == label],
                           size=min(shots, int((labels[train_index] == label).sum())), replace=False)
                for label in class_order
            ])
            model = _fit_logistic(features[chosen], labels[chosen], groups=None, seed=seed)
            fold_probs = model.predict_proba(features[test_index])
            for column, label in enumerate(model.classes_):
                probabilities[test_index, class_order.index(label)] = fold_probs[:, column]
        yield probabilities
