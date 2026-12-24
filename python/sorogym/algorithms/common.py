"""Helpers shared by the baseline algorithms: environment construction, episode rollout
of an open-loop controller, command-line overrides and output records."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Iterable

import numpy as np
import yaml

from sorogym.backends import make_backend
from sorogym.config import load_config
from sorogym.design.fin import FinDesign
from sorogym.envs.fin_env import FinEnv
from sorogym.tasks import make_task

LOG = logging.getLogger("sorogym.algorithms")
STUB_LABEL = "stub backend, not physics"
TEST_LABEL = "test backend, not physics"
NOT_PHYSICS_LABELS = {"stub": STUB_LABEL, "julia_test": TEST_LABEL}


def make_env(design: FinDesign, config: dict, evaluation: bool = False, render_mode=None) -> FinEnv:
    """A FinEnv with the task and a new backend named in the configuration."""
    return FinEnv(
        design, make_task(config["task"], config), config, make_backend(config["backend"]),
        render_mode=render_mode, evaluation=evaluation,
    )


def backend_label(config: dict) -> str:
    return NOT_PHYSICS_LABELS.get(config["backend"], config["backend"])


def warn_if_stub(config: dict) -> None:
    """Warns when the backend is the stub or the Julia test backend (neither is physics)."""
    if config["backend"] in NOT_PHYSICS_LABELS:
        LOG.warning("%s: every number from this run checks only that the code runs",
                    NOT_PHYSICS_LABELS[config["backend"]])


def run_open_loop_episode(env: FinEnv, controller, seed: int) -> float:
    """Total reward of one episode; the controller is called with the cycle index."""
    controller.reset()
    env.reset(seed=seed)
    total, cycle = 0.0, 0
    while True:
        action = np.clip(controller(float(cycle)), -1.0, 1.0).astype(np.float32)
        _, reward, terminated, truncated, _ = env.step(action)
        total += reward
        cycle += 1
        if terminated or truncated:
            return total


def episode_seeds(config: dict, count: int) -> list[int]:
    """The same episode seeds for every candidate (common random numbers)."""
    return [config["seed"] + 1000 + i for i in range(count)]


def parse_overrides(pairs: Iterable[str]) -> dict:
    """'key=value' strings -> dict; values are read as YAML (numbers, true/false, lists)."""
    overrides = {}
    for pair in pairs:
        key, separator, value = pair.partition("=")
        if not separator:
            raise SystemExit(f"--set expects key=value, got '{pair}'")
        overrides[key.strip()] = yaml.safe_load(value)
    return overrides


def common_arguments(description: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--config", default=None, help="flat YAML file (default configs/fin_base.yaml)")
    parser.add_argument("--set", nargs="*", default=[], metavar="KEY=VALUE",
                        help="override configuration values (strict: unknown keys are an error)")
    parser.add_argument("--output-directory", required=True, help="where results are written")
    return parser


def load_from_arguments(arguments) -> dict:
    return load_config(arguments.config, parse_overrides(arguments.set))


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def write_config_snapshot(output_directory: Path, config: dict) -> None:
    output_directory.mkdir(parents=True, exist_ok=True)
    with open(output_directory / "config_snapshot.yaml", "w", encoding="utf-8") as handle:
        yaml.safe_dump(config, handle, sort_keys=False)
