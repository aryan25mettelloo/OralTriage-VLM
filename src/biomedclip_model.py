from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import pandas as pd
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image


class BiomedCLIPZeroShotModel:
    """Wrapper for BiomedCLIP zero-shot inference."""

    def __init__(self, model_name: str = 'microsoft/BiomedCLIP', device: str = 'auto') -> None:
        self.model_name = model_name
        self.device = 'cuda' if device == 'auto' and torch.cuda.is_available() else ('cpu' if device == 'auto' else device)
        self.model = None
        self.processor = None

    def load(self) -> None:
        try:
            import open_clip

            if self.model_name.startswith('hf-hub:'):
                model_id = self.model_name
            else:
                model_id = 'hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224'
            self.model, _, self.processor = open_clip.create_model_and_transforms(model_id, pretrained='default', device=self.device)
            self.tokenizer = open_clip.get_tokenizer(model_id)
            self.model.eval()
        except Exception as exc:
            raise RuntimeError(
                'BiomedCLIP could not be loaded. Install open-clip-torch and verify access to '
                'hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224.'
            ) from exc

    def predict(self, image_paths: List[str | Path], class_prompts: Dict[str, str]) -> pd.DataFrame:
        if self.model is None:
            self.load()
        labels = list(class_prompts)
        prompt_groups = []
        for label in labels:
            prompts = class_prompts[label]
            prompt_groups.append(prompts if isinstance(prompts, list) else [prompts])
        flat_prompts = [prompt for group in prompt_groups for prompt in group]

        text_tokens = self.tokenizer(flat_prompts).to(self.device)
        with torch.no_grad():
            text_features = self.model.encode_text(text_tokens)
            text_features = F.normalize(text_features, dim=-1)

        grouped = []
        offset = 0
        for group in prompt_groups:
            grouped.append(text_features[offset:offset + len(group)].mean(dim=0))
            offset += len(group)
        text_features = F.normalize(torch.stack(grouped), dim=-1)

        rows: List[dict] = []
        for image_path in image_paths:
            try:
                image = self.processor(Image.open(image_path).convert('RGB')).unsqueeze(0).to(self.device)
                with torch.no_grad():
                    image_features = self.model.encode_image(image)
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
