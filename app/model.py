"""Load the trained model safely.

A joblib file is a pickle, and loading a pickle can run code. So the service loads only
files whose SHA-256 matches model/SHA256SUMS, and refuses to start otherwise. It also
checks that the installed scikit-learn is the version the model was saved with, since
pickled estimators are not guaranteed to load or behave the same across versions.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import joblib
import sklearn

MODEL_DIR = Path(os.environ.get("MODEL_DIR", Path(__file__).resolve().parents[1] / "model"))


class ModelError(RuntimeError):
    """The model files are missing, altered or incompatible."""


@dataclass(frozen=True)
class LoadedModel:
    pipeline: object
    meta: dict

    @property
    def features(self) -> list[str]:
        return self.meta["numeric_features"] + self.meta["categorical_features"]


def expected_hashes(model_dir: Path) -> dict[str, str]:
    lines = (model_dir / "SHA256SUMS").read_text().split("\n")
    pairs = (line.split() for line in lines if line.strip())
    return {name: digest for digest, name in pairs}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(model_dir: Path) -> None:
    sums = model_dir / "SHA256SUMS"
    if not sums.exists():
        raise ModelError(f"No checksum file at {sums}")
    for name, digest in expected_hashes(model_dir).items():
        path = model_dir / name
        if not path.exists():
            raise ModelError(f"Missing model file {path}")
        if sha256(path) != digest:
            raise ModelError(f"Checksum mismatch for {name}: refusing to load it")


@lru_cache(maxsize=1)
def load(model_dir: Path = MODEL_DIR) -> LoadedModel:
    model_dir = Path(model_dir)
    verify(model_dir)
    meta = json.loads((model_dir / "metadata.json").read_text())
    if meta.get("calibration_method", "none") != "none":
        raise ModelError(
            "This service serves uncalibrated models only; the metadata says "
            f"calibration is '{meta['calibration_method']}'"
        )
    trained_with = meta.get("scikit_learn_version")
    if trained_with and trained_with != sklearn.__version__:
        raise ModelError(
            f"Model saved with scikit-learn {trained_with}, but {sklearn.__version__} is installed"
        )
    return LoadedModel(pipeline=joblib.load(model_dir / "model.joblib"), meta=meta)
