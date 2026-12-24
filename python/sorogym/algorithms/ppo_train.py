"""PPO (stable-baselines3) on FinEnv for one fixed fin design (Task 02, section 2.7).

A baseline. The trained policy is scored by the mean total reward of
'ppo_evaluation_episodes' deterministic episodes on a separate evaluation environment.
Usage:

    python -m sorogym.algorithms.ppo_train --output-directory results/ppo [--set key=value ...]

The trained model is saved as ``<output>/ppo_model.zip``; its path is recorded in
``ppo_train_result.json`` and in ``run_manifest.yaml`` (``sorogym.manifest``, Task 08), which
``scripts/evaluate.py --controller ppo --checkpoint <output>/ppo_model.zip`` loads.
stable-baselines3 (and with it torch) is imported inside ``train_ppo``, after Julia has been
started for a Julia backend, because juliacall warns that the other order may crash.
"""

from __future__ import annotations

import logging
from dataclasses import asdict
from pathlib import Path

from sorogym import bridge
from sorogym.algorithms.common import (
    LOG, backend_label, common_arguments, load_from_arguments, make_env, warn_if_stub,
    write_config_snapshot, write_json,
)
from sorogym.design.fin import FinDesign
from sorogym.manifest import finish_manifest, new_manifest, write_manifest


def train_ppo(design: FinDesign, config: dict, total_timesteps: int | None = None,
              save_path: str | Path | None = None) -> dict:
    """Train PPO, evaluate it, optionally save the model; return the model and its score."""
    bridge.start_before_torch(config["backend"])
    from stable_baselines3 import PPO
    from stable_baselines3.common.evaluation import evaluate_policy
    from stable_baselines3.common.monitor import Monitor

    total_timesteps = config["ppo_total_timesteps"] if total_timesteps is None else total_timesteps
    warn_if_stub(config)
    steps_per_update = config["ppo_steps_per_update"]
    env = Monitor(make_env(design, config))
    model = PPO(
        "MlpPolicy", env, n_steps=steps_per_update, batch_size=min(64, steps_per_update),
        seed=config["seed"], device="cpu", verbose=0,
    )
    model.learn(total_timesteps=total_timesteps)

    evaluation_env = Monitor(make_env(design, config, evaluation=True))
    evaluation_env.reset(seed=config["seed"] + 1000)
    mean_return, std_return = evaluate_policy(
        model, evaluation_env, n_eval_episodes=config["ppo_evaluation_episodes"], deterministic=True
    )
    LOG.info("PPO after %d steps: mean return %.6g, standard deviation %.6g (%s)",
             total_timesteps, mean_return, std_return, backend_label(config))
    model_path = None
    if save_path is not None:
        model.save(str(save_path))
        model_path = str(Path(save_path).with_suffix(".zip"))
    env.close()
    evaluation_env.close()
    return {
        "model": model,
        "model_path": model_path,
        "total_timesteps": int(total_timesteps),
        "mean_return": float(mean_return),
        "std_return": float(std_return),
        "backend": backend_label(config),
    }


def main(argv=None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    arguments = common_arguments(__doc__.splitlines()[0]).parse_args(argv)
    config = load_from_arguments(arguments)
    output = Path(arguments.output_directory)
    write_config_snapshot(output, config)
    design = FinDesign.from_config(config)
    manifest = new_manifest(output, "ppo training", backend=config["backend"], label=backend_label(config),
                            not_physics="not physics" in backend_label(config), design=asdict(design),
                            configuration=config)
    write_manifest(output, manifest)
    try:
        result = train_ppo(design, config, save_path=output / "ppo_model")
    except BaseException as error:
        finish_manifest(output, manifest, status="failed", error=f"{type(error).__name__}: {error}")
        raise
    result.pop("model")
    write_json(output / "ppo_train_result.json", result)
    finish_manifest(output, manifest, checkpoint=result["model_path"], total_timesteps=result["total_timesteps"],
                    files=["config_snapshot.yaml", "ppo_model.zip", "ppo_train_result.json", "run_manifest.yaml"])


if __name__ == "__main__":
    main()
