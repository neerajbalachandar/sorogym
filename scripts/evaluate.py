"""Evaluation runner (Task 08 Part 1).

    .venv/bin/python scripts/evaluate.py --config <yaml> --controller constant|sine|ppo \
        [--checkpoint <path>] [--design <yaml or json>] --episodes 1 --output-directory <dir> \
        [--video] [--vtk] [--set KEY=VALUE ...] [--action A B C]

Runs evaluation episodes (``FinEnv(evaluation=True)``) of one design with one controller and
writes into the output folder:
- ``cycles.csv``: one row per cycle, with the episode and cycle numbers, the action (heave
  amplitude, frequency, stiffness), every ``CycleResult`` field and the reward;
- ``substeps.csv``: one row per snapshot with time, heave, pitch angle and the loads (force
  across the stream, streamwise force, moment about the pivot); only when the backend records
  snapshots (the Julia test backend; the stub does not);
- ``snapshots_episode_NNNN.npz``: the recorded snapshots, for ``scripts/compare_episodes.py``
  (only when snapshots are recorded);
- ``episode_NNNN.mp4`` with ``--video`` and ``vtk_episode_NNNN/`` with ``--vtk`` (Task 07);
- ``run_manifest.yaml``: git commit and dirty flag, configuration, design, controller,
  backend name and label ("test backend, not physics" or "stub backend, not physics" for the
  backends that are not physics), episode seeds, files written and status, after the pattern of
  VarFlExI's ``studies/common/run_case.py`` (``sorogym.manifest``).

Controllers: ``constant`` (``--action``, normalized, default 0 0 0), ``sine`` (the stiffness
schedule of ``scripts/animate_episode.py``: one period over the episode) and ``ppo`` (a
stable-baselines3 checkpoint saved by ``sorogym.algorithms.ppo_train``, ``--checkpoint``,
deterministic actions). ``--design`` gives design values (keys of ``FinDesign``) that replace
those of the configuration. Episode seeds are those of the baseline algorithms
(configuration seed + 1000 + episode number).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import traceback
from dataclasses import asdict
from pathlib import Path

import numpy as np
import yaml

CYCLE_COLUMNS = ("episode", "cycle", "heave_amplitude", "frequency", "spring_stiffness", "mean_thrust",
                 "mean_input_power", "pitch_amplitude", "pitch_phase_lag", "mean_pivot_moment",
                 "energy_residual", "unstable", "reward")
SUBSTEP_COLUMNS = ("episode", "cycle", "substep", "time", "heave", "pitch_angle", "force_across_stream",
                   "streamwise_force", "moment_about_pivot")
UNITS = {
    "heave_amplitude": "metre", "frequency": "hertz", "spring_stiffness": "newton metre per radian",
    "mean_thrust": "newton (upstream positive)", "mean_input_power": "watt", "pitch_amplitude": "radian",
    "pitch_phase_lag": "radian (pitch behind heave)", "mean_pivot_moment": "newton metre",
    "energy_residual": "dimensionless (not a number for the test backend)", "time": "second", "heave": "metre",
    "pitch_angle": "radian", "force_across_stream": "newton", "streamwise_force": "newton",
    "moment_about_pivot": "newton metre (positive nose up)",
}


def parse_arguments(argv=None):
    parser = argparse.ArgumentParser(description="Evaluation runner (Task 08).")
    parser.add_argument("--config", required=True, help="flat YAML configuration")
    parser.add_argument("--controller", choices=("constant", "sine", "ppo"), required=True)
    parser.add_argument("--checkpoint", default=None, help="stable-baselines3 checkpoint (ppo controller)")
    parser.add_argument("--design", default=None, help="YAML or JSON file of design values")
    parser.add_argument("--episodes", type=int, default=1)
    parser.add_argument("--output-directory", required=True)
    parser.add_argument("--video", action="store_true", help="write episode_NNNN.mp4 (Task 07)")
    parser.add_argument("--vtk", action="store_true", help="write vtk_episode_NNNN/ (Task 07)")
    parser.add_argument("--set", nargs="*", default=[], metavar="KEY=VALUE",
                        help="override configuration values (strict: unknown keys are an error)")
    parser.add_argument("--action", nargs=3, type=float, default=[0.0, 0.0, 0.0],
                        help="normalized action of the constant controller")
    arguments = parser.parse_args(argv)
    if arguments.controller == "ppo" and arguments.checkpoint is None:
        parser.error("the ppo controller needs --checkpoint")
    if arguments.episodes < 1:
        parser.error("--episodes must be at least 1")
    return arguments


def read_design_file(path) -> dict:
    from sorogym.config import DESIGN_KEYS

    path = Path(path)
    text = path.read_text(encoding="utf-8")
    values = json.loads(text) if path.suffix.lower() == ".json" else yaml.safe_load(text)
    if not isinstance(values, dict):
        raise SystemExit(f"{path}: the design file must hold a mapping of design keys")
    unknown = sorted(set(values) - set(DESIGN_KEYS))
    if unknown:
        raise SystemExit(f"{path}: not design keys: {unknown} (design keys: {list(DESIGN_KEYS)})")
    return values


def file_md5(path: Path) -> str:
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


class PolicyController:
    """Deterministic actions of a stable-baselines3 policy from the observation."""

    def __init__(self, checkpoint):
        from stable_baselines3 import PPO

        self.checkpoint = Path(checkpoint)
        self.model = PPO.load(str(self.checkpoint), device="cpu")

    def reset(self) -> None:
        pass

    def act(self, observation) -> np.ndarray:
        action, _ = self.model.predict(observation, deterministic=True)
        return np.asarray(action, dtype=np.float32)

    def describe(self) -> dict:
        return {"name": "ppo", "checkpoint": str(self.checkpoint), "checkpoint_md5": file_md5(self.checkpoint),
                "deterministic": True}


def make_controller(arguments, config: dict):
    from sorogym.controllers.schedules import ConstantController, stiffness_sine_controller

    if arguments.controller == "constant":
        return ConstantController(arguments.action)
    if arguments.controller == "sine":
        controller = stiffness_sine_controller(config, config["cycles_per_episode"])
        controller.describe = lambda: {  # noqa: E731
            "name": "sine", "schedule": "stiffness only, one period over the episode (PureSinWaveOpenLoop)",
            "parameters": [float(v) for v in controller.get_parameters()],
            "strength": config["sine_controller_strength"],
            "omega_multiplier": config["sine_controller_omega_multiplier"],
        }
        return controller
    return PolicyController(arguments.checkpoint)


def _value(value):
    if isinstance(value, float) and math.isnan(value):
        return "nan"
    return value


def main(argv=None) -> dict:
    arguments = parse_arguments(argv)
    from sorogym import bridge
    from sorogym.algorithms.common import backend_label, episode_seeds, parse_overrides
    from sorogym.config import load_config
    from sorogym.manifest import finish_manifest, new_manifest, write_manifest

    output = Path(arguments.output_directory)
    output.mkdir(parents=True, exist_ok=True)
    overrides = parse_overrides(arguments.set)
    design_values = read_design_file(arguments.design) if arguments.design else {}
    overrides.update(design_values)
    if arguments.vtk:
        overrides["write_vtk_during_evaluation"] = True
    config = load_config(arguments.config, overrides=overrides)
    bridge.start_before_torch(config["backend"])  # before stable-baselines3 imports torch

    from sorogym.backends import make_backend
    from sorogym.design.fin import FinDesign
    from sorogym.envs.fin_env import FinEnv
    from sorogym.tasks import make_task

    design = FinDesign.from_config(config)
    backend = make_backend(config["backend"])
    records = callable(getattr(backend, "snapshots", None))
    if (arguments.video or arguments.vtk) and not records:
        raise SystemExit(f"the backend '{config['backend']}' records no snapshots, so it gives no video or VTK files")
    if arguments.vtk:
        backend.set_vtk_directory(output / "vtk_episode_0000")
    controller = make_controller(arguments, config)
    label = backend_label(config)
    seeds = episode_seeds(config, arguments.episodes)
    manifest = new_manifest(
        output, "evaluation",
        backend=config["backend"], label=label, not_physics="not physics" in label,
        controller=controller.describe(), design=asdict(design),
        design_file=str(arguments.design) if arguments.design else None,
        configuration_file=str(arguments.config), configuration=config,
        episodes=arguments.episodes, episode_seeds=seeds, snapshots_recorded=records,
        units=UNITS,
    )
    write_manifest(output, manifest)

    env = FinEnv(design, make_task(config["task"], config), config, backend, evaluation=True,
                 record_snapshots=records)
    files = ["run_manifest.yaml", "cycles.csv"]
    episode_summaries = []
    try:
        cycle_file = open(output / "cycles.csv", "w", newline="", encoding="utf-8")
        substep_file = open(output / "substeps.csv", "w", newline="", encoding="utf-8") if records else None
        cycle_writer = csv.writer(cycle_file)
        cycle_writer.writerow(CYCLE_COLUMNS)
        substep_writer = None
        if substep_file is not None:
            substep_writer = csv.writer(substep_file)
            substep_writer.writerow(SUBSTEP_COLUMNS)
            files.append("substeps.csv")
        for episode, seed in enumerate(seeds):
            if arguments.vtk:
                backend.set_vtk_directory(output / f"vtk_episode_{episode:04d}")
            controller.reset()
            observation, _ = env.reset(seed=seed)
            total, cycle = 0.0, 0
            while True:
                if isinstance(controller, PolicyController):
                    action = controller.act(observation)
                else:
                    action = np.clip(controller(float(cycle)), -1.0, 1.0).astype(np.float32)
                observation, reward, terminated, truncated, info = env.step(action)
                result = info["cycle_result"]
                cycle_writer.writerow([episode, cycle + 1, info["heave_amplitude"], info["frequency"],
                                       info["spring_stiffness"]] +
                                      [_value(float("nan") if result[k] is None else result[k])
                                       for k in CYCLE_COLUMNS[5:12]] + [reward])
                total += reward
                cycle += 1
                if terminated or truncated:
                    break
            summary = {"episode": episode, "seed": seed, "cycles": cycle, "terminated": bool(terminated),
                       "total_reward": float(total)}
            if records:
                for k, snapshot in enumerate(env.episode_snapshots):
                    for n in range(len(snapshot["times"])):
                        substep_writer.writerow([episode, k + 1, n + 1] + [float(snapshot[name][n]) for name in (
                            "times", "heave", "pitch", "force_across_stream", "streamwise_force", "moment_about_pivot")])
                from sorogym.visualize.episode_io import save_episode_snapshots

                name = f"snapshots_episode_{episode:04d}.npz"
                save_episode_snapshots(output / name, env.episode_snapshots)
                files.append(name)
                summary["snapshots"] = sum(len(s["times"]) for s in env.episode_snapshots)
            if arguments.video:
                from sorogym.visualize.animate import count_video_frames, write_episode_video

                name = f"episode_{episode:04d}.mp4"
                video = write_episode_video(env.episode_snapshots, config, output / name)
                summary["video"] = {"file": name, "frames": video["frames"],
                                    "frames_read_back": count_video_frames(output / name),
                                    "bytes": (output / name).stat().st_size, "watermark": video["watermark"]}
                files.append(name)
            if arguments.vtk:
                folder = output / f"vtk_episode_{episode:04d}"
                summary["vtk"] = {"folder": folder.name, "files": len(list(folder.iterdir()))}
                files.append(folder.name + "/")
            episode_summaries.append(summary)
        cycle_file.close()
        if substep_file is not None:
            substep_file.close()
    except BaseException as error:
        finish_manifest(output, manifest, status="failed", error=f"{type(error).__name__}: {error}",
                        traceback=traceback.format_exc(), episode_summaries=episode_summaries)
        raise
    finally:
        env.close()
    finish_manifest(output, manifest, files=files, episode_summaries=episode_summaries)
    print(yaml.safe_dump({"output_directory": str(output), "backend": config["backend"], "label": label,
                          "files": files, "episodes": episode_summaries}, sort_keys=False, default_flow_style=None))
    return manifest


if __name__ == "__main__":
    main(sys.argv[1:])
