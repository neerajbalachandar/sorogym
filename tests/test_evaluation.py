"""Evaluation runner, PPO checkpoint and comparison video (Task 08 Part 4, tests 1 to 4).

Stub backend and test backend, not physics: these tests check files and the pipeline only.
"""

from __future__ import annotations

import csv
import importlib.util
from pathlib import Path

import pytest
import yaml

from sorogym.config import REPOSITORY_ROOT
from sorogym.visualize.animate import count_video_frames

TEST_CONFIG = str(REPOSITORY_ROOT / "configs" / "fin_test_animation.yaml")
SMALL = ["steps_per_cycle=8", "test_wake_length_chords=3.0", "animation_width_pixels=320",
         "animation_height_pixels=192"]


def load_script(name: str):
    spec = importlib.util.spec_from_file_location(f"script_{name}", REPOSITORY_ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


evaluate = load_script("evaluate")
compare_episodes = load_script("compare_episodes")


def stub_config_file(tmp_path: Path) -> str:
    """The test configuration with the stub backend (its design values are set)."""
    from sorogym.config import load_config

    config = load_config(TEST_CONFIG, overrides={"backend": "stub"})
    path = tmp_path / "stub_config.yaml"
    path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return str(path)


def rows(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# Tests 1 and 2 --------------------------------------------------------------------------
def test_evaluate_with_the_test_backend_writes_every_file(tmp_path):
    output = tmp_path / "test_backend_run"
    evaluate.main(["--config", TEST_CONFIG, "--controller", "sine", "--episodes", "2", "--output-directory",
                   str(output), "--video", "--vtk", "--set", "cycles_per_episode=3", *SMALL])
    names = sorted(p.name for p in output.iterdir())
    print(f"files: {names}")
    for name in ("cycles.csv", "substeps.csv", "run_manifest.yaml", "episode_0000.mp4", "episode_0001.mp4",
                 "snapshots_episode_0000.npz", "snapshots_episode_0001.npz", "vtk_episode_0000", "vtk_episode_0001"):
        assert name in names
    cycles = rows(output / "cycles.csv")
    substeps = rows(output / "substeps.csv")
    print(f"cycles.csv rows {len(cycles)} (expected 6), substeps.csv rows {len(substeps)} (expected 48)")
    assert len(cycles) == 2 * 3 and [int(r["cycle"]) for r in cycles] == [1, 2, 3, 1, 2, 3]
    assert set(evaluate.CYCLE_COLUMNS) == set(cycles[0])
    assert len(substeps) == 2 * 3 * 8
    assert count_video_frames(output / "episode_0000.mp4") == 24
    assert len(list((output / "vtk_episode_0001").glob("fin_*.vtk"))) == 24
    manifest = yaml.safe_load((output / "run_manifest.yaml").read_text())
    print(f"manifest: backend {manifest['backend']}, label {manifest['label']}, status {manifest['status']}, "
          f"git {manifest['git']}")
    assert manifest["backend"] == "julia_test"
    assert manifest["label"] == "test backend, not physics" and manifest["not_physics"] is True
    assert manifest["status"] == "completed"
    assert set(manifest["git"]) == {"commit", "dirty_worktree"}
    assert manifest["configuration"]["backend"] == "julia_test"
    assert manifest["design"]["chord"] == 0.1 and manifest["controller"]["name"] == "sine"


def test_evaluate_with_the_stub_backend_writes_its_files(tmp_path):
    output = tmp_path / "stub_run"
    design = tmp_path / "design.json"
    design.write_text('{"joint_damping": 0.002}', encoding="utf-8")
    evaluate.main(["--config", stub_config_file(tmp_path), "--controller", "constant", "--episodes", "1",
                   "--design", str(design), "--output-directory", str(output), "--set", "cycles_per_episode=4"])
    names = sorted(p.name for p in output.iterdir())
    print(f"files: {names}")
    # The stub records no snapshots: no substeps.csv, snapshots, video or VTK (Part 1: "only when recorded").
    assert names == ["cycles.csv", "run_manifest.yaml"]
    assert len(rows(output / "cycles.csv")) == 4
    manifest = yaml.safe_load((output / "run_manifest.yaml").read_text())
    print(f"manifest: backend {manifest['backend']}, label {manifest['label']}")
    assert manifest["backend"] == "stub" and manifest["label"] == "stub backend, not physics"
    assert manifest["design"]["joint_damping"] == 0.002
    with pytest.raises(SystemExit, match="records no snapshots"):
        evaluate.main(["--config", stub_config_file(tmp_path), "--controller", "constant", "--output-directory",
                       str(tmp_path / "stub_video"), "--video"])


# Test 3 ---------------------------------------------------------------------------------
def test_ppo_checkpoint_from_ppo_train_runs_in_evaluate(tmp_path):
    from sorogym.algorithms import ppo_train

    training = tmp_path / "ppo_training"
    ppo_train.main(["--config", TEST_CONFIG, "--output-directory", str(training), "--set",
                    "ppo_total_timesteps=64", "ppo_steps_per_update=32", "ppo_evaluation_episodes=1",
                    "cycles_per_episode=4", *SMALL])
    train_manifest = yaml.safe_load((training / "run_manifest.yaml").read_text())
    checkpoint = Path(train_manifest["checkpoint"])
    print(f"training manifest: status {train_manifest['status']}, checkpoint {checkpoint.name}, "
          f"label {train_manifest['label']}")
    assert train_manifest["status"] == "completed" and checkpoint.exists()
    output = tmp_path / "ppo_evaluation"
    evaluate.main(["--config", TEST_CONFIG, "--controller", "ppo", "--checkpoint", str(checkpoint),
                   "--episodes", "1", "--output-directory", str(output), "--video", "--set",
                   "cycles_per_episode=4", *SMALL])
    manifest = yaml.safe_load((output / "run_manifest.yaml").read_text())
    print(f"evaluation manifest: status {manifest['status']}, controller {manifest['controller']}, "
          f"episodes {manifest['episode_summaries']}")
    assert manifest["status"] == "completed" and manifest["controller"]["name"] == "ppo"
    assert len(rows(output / "cycles.csv")) == 4
    assert count_video_frames(output / "episode_0000.mp4") == 4 * 8


# Test 4 ---------------------------------------------------------------------------------
def test_comparison_has_the_longest_run_and_one_colour_scale(tmp_path):
    from sorogym.visualize.compare import ComparisonRenderer
    from sorogym.visualize.episode_io import load_episode_snapshots

    folders = []
    for name, cycles, action in (("short", 2, "-1"), ("long", 3, "1"), ("middle", 2, "0")):
        folder = tmp_path / name
        evaluate.main(["--config", TEST_CONFIG, "--controller", "constant", "--action", "0", "0", action,
                       "--output-directory", str(folder), "--set", f"cycles_per_episode={cycles}",
                       "test_pitch_mode=oscillator", *SMALL])
        folders.append(str(folder))
    result = compare_episodes.main(["--runs", *folders, "--output", str(tmp_path / "comparison.mp4")])
    print(f"comparison: frames {result['frames']}, read back {result['frames_read_back']}, longest run "
          f"{result['longest_run_frames']}, colour scales {result['colour_scales']}, watermark {result['watermark']}")
    assert result["frames"] == result["frames_read_back"] == 3 * 8 == result["longest_run_frames"]
    assert len({tuple(scale) for scale in result["colour_scales"]}) == 1
    assert result["watermark"] is True
    runs = [{"title": f, "snapshots": load_episode_snapshots(Path(f) / "snapshots_episode_0000.npz")} for f in folders]
    renderer = ComparisonRenderer(runs, 320, 192)
    renderer.draw(0)
    first = renderer.colour_scales()
    renderer.draw(renderer.frame_count - 1)
    assert renderer.colour_scales() == first
    import numpy as np

    largest = max(float(np.max(np.abs(s["particle_strengths"]))) for run in runs for s in run["snapshots"])
    assert first[0][1] == pytest.approx(largest)
    with pytest.raises(SystemExit):
        compare_episodes.main(["--runs", folders[0], "--output", str(tmp_path / "one.mp4")])
