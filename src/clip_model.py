from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image


class CLIPZeroShotModel:
    """Wrapper for CLIP zero-shot inference."""

    def __init__(self, model_name: str = 'openai/clip-vit-base-patch32', device: str = 'auto') -> None:
        self.model_name = model_name
        self.device = 'cuda' if device == 'auto' and torch.cuda.is_available() else ('cpu' if device == 'auto' else device)
        self.model = None
        self.processor = None

    def load(self) -> None:
        try:
            from transformers import CLIPModel, CLIPProcessor

            self.processor = CLIPProcessor.from_pretrained(self.model_name)
            self.model = CLIPModel.from_pretrained(self.model_name).to(self.device)
            self.model.eval()
            return
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(
                'CLIP dependencies are not installed or the checkpoint could not be downloaded. '
                'Install requirements.txt and retry.'
            ) from exc

    def _score_row(self, image_paths: List[str | Path], class_prompts: Dict[str, str]) -> pd.DataFrame:
        rows: List[Dict[str, Any]] = []
        labels = list(class_prompts)
        prompt_groups = []
        prompt_labels = []
        for label in labels:
            prompts = class_prompts[label]
            if isinstance(prompts, str):
                prompts = [prompts]
            prompt_groups.append(prompts)
            prompt_labels.extend([label] * len(prompts))
        flat_prompts = [prompt for group in prompt_groups for prompt in group]

        text_inputs = self.processor(text=flat_prompts, return_tensors='pt', padding=True)
        text_inputs = {key: value.to(self.device) for key, value in text_inputs.items()}
        with torch.no_grad():
            text_features = self._extract_features(self.model.get_text_features(**text_inputs))
            text_features = F.normalize(text_features, dim=-1)

        grouped_text_features = []
        offset = 0
        for group in prompt_groups:
            grouped_text_features.append(text_features[offset:offset + len(group)].mean(dim=0))
            offset += len(group)
        text_features = F.normalize(torch.stack(grouped_text_features), dim=-1)

        for image_path in image_paths:
            try:
                image = Image.open(image_path).convert('RGB')
                inputs = self.processor(images=image, return_tensors='pt')
                inputs = {key: value.to(self.device) for key, value in inputs.items()}
                with torch.no_grad():
                    image_features = self._extract_features(self.model.get_image_features(**inputs))
                    image_features = F.normalize(image_features, dim=-1)
                    similarities = (100.0 * image_features @ text_features.T).softmax(dim=-1).cpu().numpy()[0]
                predicted_index = int(similarities.argmax())
                top_two = np.sort(similarities)[-2:]
                entropy = float(-(similarities * np.log(np.clip(similarities, 1e-12, 1.0))).sum())
                margin = float(top_two[-1] - top_two[-2]) if len(top_two) > 1 else 1.0
                for index, label in enumerate(labels):
                    rows.append({
                        'image_path': str(image_path),
                        'label': label,
                        'prompt': ' | '.join(prompt_groups[index]),
                        'score': float(similarities[index]),
                        'predicted_label': labels[predicted_index],
                        'confidence': float(similarities[predicted_index]),
                        'entropy': entropy,
                        'margin': margin,
                    })
            except Exception as exc:
                rows.append({
                    'image_path': str(image_path),
                    'label': '',
                    'prompt': '',
                    'score': 0.0,
                    'predicted_label': 'invalid',
                    'confidence': 0.0,
                    'error': str(exc),
                })
        return pd.DataFrame(rows)

    @staticmethod
    def _extract_features(output: Any) -> torch.Tensor:
        if isinstance(output, torch.Tensor):
            return output
        if hasattr(output, 'pooler_output') and output.pooler_output is not None:
            return output.pooler_output
        if isinstance(output, (tuple, list)) and output and isinstance(output[0], torch.Tensor):
            return output[0]
        raise TypeError(f'Unsupported CLIP feature output: {type(output).__name__}')

    def predict(self, image_paths: List[str | Path], class_prompts: Dict[str, str]) -> pd.DataFrame:
        if self.model is None:
            self.load()
        return self._score_row(image_paths, class_prompts)
