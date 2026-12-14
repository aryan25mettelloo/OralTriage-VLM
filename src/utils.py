from __future__ import annotations

import random
from pathlib import Path
from typing import Any, Dict, Iterable

import numpy as np
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except Exception:
        pass


def ensure_directories(paths: Iterable[str | Path]) -> None:
    for path in paths:
        Path(path).mkdir(parents=True, exist_ok=True)


def load_config(path: str | Path | None = None) -> Dict[str, Any]:
    config_path = Path(path) if path else PROJECT_ROOT / 'configs' / 'config.yaml'
    with open(config_path, 'r', encoding='utf-8') as file:
        config = yaml.safe_load(file) or {}
    return config


def relpath(path: str | Path) -> str:
    return str(Path(path).resolve().relative_to(PROJECT_ROOT.resolve()))
