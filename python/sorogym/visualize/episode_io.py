"""Saving and loading the recorded snapshots of an episode (Task 08).

``scripts/evaluate.py`` saves ``env.episode_snapshots`` as ``snapshots_episode_NNNN.npz``
(compressed NumPy archive) so that ``scripts/compare_episodes.py`` can draw finished runs side
by side. Each cycle's arrays are stored under ``cycle_KKKK__<name>``; text and numbers are
stored as 0-dimensional arrays and come back as Python values.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

_SEPARATOR = "__"


def save_episode_snapshots(path, episode_snapshots: list[dict]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    arrays = {"cycle_count": np.asarray(len(episode_snapshots))}
    for k, snapshot in enumerate(episode_snapshots):
        for name, value in snapshot.items():
            arrays[f"cycle_{k:04d}{_SEPARATOR}{name}"] = np.asarray(value)
    np.savez_compressed(path, **arrays)
    return path


def load_episode_snapshots(path) -> list[dict]:
    with np.load(Path(path), allow_pickle=False) as archive:
        count = int(archive["cycle_count"])
        episode = [dict() for _ in range(count)]
        for key in archive.files:
            if key == "cycle_count":
                continue
            prefix, name = key.split(_SEPARATOR, 1)
            value = archive[key]
            episode[int(prefix.removeprefix("cycle_"))][name] = value.item() if value.ndim == 0 else value
    return episode
