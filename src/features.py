"""Shared, cached image/text embeddings for CLIP and BiomedCLIP.

Every experiment (three prompt strategies, label-free calibration, linear probes and few-shot
repeats) uses the same frozen image embeddings. Encoding each image once per model and caching
the result to disk makes the full pipeline fast to rerun and guarantees that every experiment
sees identical features.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Sequence

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image


def _resolve_device(device: str) -> str:
    if device == 'auto':
        return 'cuda' if torch.cuda.is_available() else 'cpu'
    return device


def _as_tensor(output) -> torch.Tensor:
    if isinstance(output, torch.Tensor):
        return output
    if hasattr(output, 'pooler_output') and output.pooler_output is not None:
        return output.pooler_output
    if isinstance(output, (tuple, list)) and output and isinstance(output[0], torch.Tensor):
        return output[0]
    raise TypeError(f'Unsupported feature output: {type(output).__name__}')


class EmbeddingBackend:
    """Common interface: L2-normalised image and text embeddings as numpy arrays."""

    name: str = 'backend'
    logit_scale: float = 100.0

    def encode_images(self, image_paths: Sequence[str], batch_size: int = 32) -> np.ndarray:
        raise NotImplementedError

    def encode_texts(self, texts: Sequence[str]) -> np.ndarray:
        raise NotImplementedError


class CLIPBackend(EmbeddingBackend):
    def __init__(self, model_name: str = 'openai/clip-vit-base-patch32', device: str = 'auto') -> None:
        from transformers import CLIPModel, CLIPProcessor

        self.name = 'clip'
        self.model_name = model_name
        self.device = _resolve_device(device)
        self.processor = CLIPProcessor.from_pretrained(model_name)
        self.model = CLIPModel.from_pretrained(model_name).to(self.device).eval()
        self.logit_scale = float(self.model.logit_scale.exp().item())

    @torch.no_grad()
    def encode_images(self, image_paths: Sequence[str], batch_size: int = 32) -> np.ndarray:
        chunks = []
        for start in range(0, len(image_paths), batch_size):
            images = [Image.open(path).convert('RGB') for path in image_paths[start:start + batch_size]]
            inputs = self.processor(images=images, return_tensors='pt')
            inputs = {key: value.to(self.device) for key, value in inputs.items()}
            features = _as_tensor(self.model.get_image_features(**inputs))
            chunks.append(F.normalize(features, dim=-1).cpu().numpy())
        return np.vstack(chunks).astype(np.float32)

    @torch.no_grad()
    def encode_texts(self, texts: Sequence[str]) -> np.ndarray:
        inputs = self.processor(text=list(texts), return_tensors='pt', padding=True, truncation=True)
        inputs = {key: value.to(self.device) for key, value in inputs.items()}
        features = _as_tensor(self.model.get_text_features(**inputs))
        return F.normalize(features, dim=-1).cpu().numpy().astype(np.float32)


class BiomedCLIPBackend(EmbeddingBackend):
    HUB_ID = 'hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224'

    def __init__(self, model_name: str = 'microsoft/BiomedCLIP', device: str = 'auto') -> None:
        import open_clip

        self.name = 'biomedclip'
        model_id = model_name if model_name.startswith('hf-hub:') else self.HUB_ID
        self.device = _resolve_device(device)
        self.model, _, self.preprocess = open_clip.create_model_and_transforms(
            model_id, pretrained='default', device=self.device,
        )
        self.tokenizer = open_clip.get_tokenizer(model_id)
        self.model.eval()
        self.logit_scale = float(self.model.logit_scale.exp().item())

    @torch.no_grad()
    def encode_images(self, image_paths: Sequence[str], batch_size: int = 32) -> np.ndarray:
        chunks = []
        for start in range(0, len(image_paths), batch_size):
            batch = torch.stack([
                self.preprocess(Image.open(path).convert('RGB'))
                for path in image_paths[start:start + batch_size]
            ]).to(self.device)
            features = self.model.encode_image(batch)
            chunks.append(F.normalize(features, dim=-1).cpu().numpy())
        return np.vstack(chunks).astype(np.float32)

    @torch.no_grad()
    def encode_texts(self, texts: Sequence[str]) -> np.ndarray:
        tokens = self.tokenizer(list(texts)).to(self.device)
        features = self.model.encode_text(tokens)
        return F.normalize(features, dim=-1).cpu().numpy().astype(np.float32)


def load_backend(name: str, config: dict) -> EmbeddingBackend:
    model_config = config['models'][name]
    if name == 'clip':
        return CLIPBackend(model_config['model_name'], model_config.get('device', 'auto'))
    if name == 'biomedclip':
        return BiomedCLIPBackend(model_config['model_name'], model_config.get('device', 'auto'))
    raise ValueError(f'Unknown backend: {name}')


def _cache_file(cache_dir: Path, backend_name: str, image_paths: Sequence[str]) -> Path:
    digest = hashlib.sha1('\n'.join(sorted(map(str, image_paths))).encode('utf-8')).hexdigest()[:12]
    return cache_dir / f'{backend_name}_image_embeddings_{digest}.npz'


def cached_image_embeddings(
    backend: EmbeddingBackend,
    image_paths: Sequence[str],
    cache_dir: str | Path,
    batch_size: int = 32,
) -> np.ndarray:
    """Return embeddings aligned with ``image_paths``, computing and caching them if needed."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    image_paths = [str(path) for path in image_paths]
    cache_path = _cache_file(cache_dir, backend.name, image_paths)
    if cache_path.exists():
        cached = np.load(cache_path, allow_pickle=False)
        index = {path: row for row, path in enumerate(cached['paths'].tolist())}
        if all(path in index for path in image_paths):
            print(f'[{backend.name}] loaded cached embeddings from {cache_path.name}')
            return cached['features'][[index[path] for path in image_paths]]

    print(f'[{backend.name}] encoding {len(image_paths)} images ...')
    features = backend.encode_images(image_paths, batch_size=batch_size)
    np.savez_compressed(cache_path, paths=np.asarray(image_paths), features=features)
    return features
