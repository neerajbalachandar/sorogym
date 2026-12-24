"""Animate one evaluation episode (Task 07 Part 4).

    .venv/bin/python scripts/animate_episode.py --config configs/fin_test_animation.yaml \
        --controller constant|sine --cycles 6 --output docs/media/<name>.mp4 [--gif] [--vtk] \
        [--set KEY=VALUE ...] [--action A B C] [--seed N]

Runs one evaluation episode with snapshot recording on (``FinEnv(evaluation=True,
record_snapshots=True)``), then writes the video (``sorogym.visualize.animate``) and, if asked,
a GIF next to it (same name, ``.gif``) and the VTK series of the episode
(``<output folder>/vtk_<output name>/``, written by the backend during the episode).

Controllers (normalized actions in [-1, 1]: heave amplitude, frequency, stiffness):
- ``constant``: the action given by ``--action`` in every cycle (default 0 0 0, the middle of
  the bounds);
- ``sine``: SoftZoo's pure sine wave over the cycle index (``PureSinWaveOpenLoop``) acting on the
  stiffness only (amplitudes 0, 0, 1), with one period over the episode, so the stiffness rises
  from the middle of its range to the top, falls to the bottom and comes back. Heave amplitude
  and frequency stay at the middle of their bounds.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import yaml


def parse_arguments(argv=None):
    parser = argparse.ArgumentParser(description="Animate one evaluation episode (Task 07).")
    parser.add_argument("--config", required=True, help="flat YAML configuration")
    parser.add_argument("--controller", choices=("constant", "sine"), required=True)
    parser.add_argument("--cycles", type=int, required=True, help="cycles in the episode")
    parser.add_argument("--output", required=True, help="MP4 file to write")
    parser.add_argument("--gif", action="store_true", help="also write a GIF at reduced size")
    parser.add_argument("--vtk", action="store_true", help="also write the VTK series for ParaView")
    parser.add_argument("--set", nargs="*", default=[], metavar="KEY=VALUE",
                        help="override configuration values (strict: unknown keys are an error)")
    parser.add_argument("--action", nargs=3, type=float, default=[0.0, 0.0, 0.0],
                        help="normalized action of the constant controller")
    parser.add_argument("--seed", type=int, default=None, help="episode seed (default: the configuration's seed)")
    return parser.parse_args(argv)


def make_controller(name: str, config: dict, cycles: int, action):
    from sorogym.controllers.schedules import ConstantController, stiffness_sine_controller

    if name == "constant":
        return ConstantController(action)
    return stiffness_sine_controller(config, cycles)


def main(argv=None) -> dict:
    arguments = parse_arguments(argv)
    from sorogym.algorithms.common import parse_overrides
    from sorogym.config import load_config

    overrides = parse_overrides(arguments.set)
    overrides["cycles_per_episode"] = arguments.cycles
    overrides["write_vtk_during_evaluation"] = bool(arguments.vtk)
    config = load_config(arguments.config, overrides=overrides)
    if config["backend"].startswith("julia"):
        import juliacall  # noqa: F401  (before anything that may import torch)

    from sorogym.backends import make_backend
    from sorogym.design.fin import FinDesign
    from sorogym.envs.fin_env import FinEnv
    from sorogym.tasks import make_task
    from sorogym.visualize.animate import count_video_frames, write_episode_video

    output = Path(arguments.output)
    design = FinDesign.from_config(config)
    backend = make_backend(config["backend"])
    vtk_directory = output.parent / f"vtk_{output.stem}"
    if arguments.vtk:
        if not hasattr(backend, "set_vtk_directory"):
            raise SystemExit(f"the backend '{config['backend']}' does not write VTK files")
        backend.set_vtk_directory(vtk_directory)
    env = FinEnv(design, make_task(config["task"], config), config, backend, evaluation=True, record_snapshots=True)
    controller = make_controller(arguments.controller, config, arguments.cycles, arguments.action)
    controller.reset()
    seed = config["seed"] if arguments.seed is None else arguments.seed
    _, reset_info = env.reset(seed=seed)
    actions, cycle = [], 0
    while True:
        action = np.clip(controller(float(cycle)), -1.0, 1.0).astype(np.float32)
        _, _, terminated, truncated, info = env.step(action)
        actions.append([info["heave_amplitude"], info["frequency"], info["spring_stiffness"]])
        cycle += 1
        if terminated or truncated:
            break
    gif_path = output.with_suffix(".gif") if arguments.gif else None
    result = write_episode_video(env.episode_snapshots, config, output, gif_path=gif_path)
    result["frames_read_back"] = count_video_frames(output)
    result["cycles"] = cycle
    result["terminated"] = bool(terminated)
    result["actions"] = actions
    result["gust"] = reset_info["gust"]
    result["controller"] = arguments.controller
    result["backend"] = config["backend"]
    result["mp4_bytes"] = output.stat().st_size
    if gif_path is not None:
        result["gif_bytes"] = gif_path.stat().st_size
    if arguments.vtk:
        files = sorted(vtk_directory.iterdir())
        result["vtk_directory"] = str(vtk_directory)
        result["vtk_files"] = len(files)
        result["vtk_bytes"] = sum(f.stat().st_size for f in files)
    env.close()
    print(yaml.safe_dump({"command": " ".join(sys.argv), **{k: (list(v) if isinstance(v, tuple) else v)
                                                              for k, v in result.items()}}, sort_keys=False, default_flow_style=None))
    return result


if __name__ == "__main__":
    main()
