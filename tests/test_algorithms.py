"""The baseline algorithms run (Task 02, Part 3, test 4). Stub backend, not physics:
these tests check only that the code runs; they measure nothing physical."""

from __future__ import annotations

import json

from sorogym.algorithms.cmaes_control import optimize_sine_controller
from sorogym.algorithms.codesign_loop import run_codesign
from sorogym.algorithms.ppo_train import train_ppo


def test_ppo_runs_a_few_thousand_steps(stub_design, stub_config, tmp_path):
    result = train_ppo(stub_design, stub_config, total_timesteps=2048, save_path=tmp_path / "ppo_model")
    assert result["model"].num_timesteps >= 2048
    assert (tmp_path / "ppo_model.zip").exists()
    assert result["backend"] == "stub backend, not physics"


def test_cmaes_runs_a_few_generations(stub_design, stub_config):
    result = optimize_sine_controller(stub_design, stub_config, generations=3, population=4)
    assert len(result["history"]) == 3
    assert len(result["best_parameters"]) == 9  # pure sine: amplitude, omega, phase per action


def test_codesign_loop_runs_two_designs(stub_config, tmp_path):
    config = dict(stub_config, cmaes_generations=1, cmaes_population=2)
    records = run_codesign(config, tmp_path, generations=1, population=2)
    assert len(records) == 2
    lines = (tmp_path / "codesign_records.jsonl").read_text().splitlines()
    assert [json.loads(line)["index"] for line in lines] == [0, 1]
    assert (tmp_path / "config_snapshot.yaml").exists()
    assert (tmp_path / "codesign_best.json").exists()
