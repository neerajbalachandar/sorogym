"""CMA-ES over the sine controller's parameters for one fixed fin design (Task 02, 2.7).

A baseline: each candidate parameter vector is scored by the mean total reward of
'cmaes_episodes_per_candidate' episodes, with the same episode seeds for every
candidate. Usage:

    python -m sorogym.algorithms.cmaes_control --output-directory results/cmaes [--set key=value ...]
"""

from __future__ import annotations

import logging
from pathlib import Path

import cma
import numpy as np

from sorogym.algorithms.common import (
    LOG, backend_label, common_arguments, episode_seeds, load_from_arguments, make_env,
    run_open_loop_episode, warn_if_stub, write_config_snapshot, write_json,
)
from sorogym.controllers.sine import make_sine_controller
from sorogym.design.fin import FinDesign
from sorogym.envs.fin_env import ACTION_NAMES


def optimize_sine_controller(design: FinDesign, config: dict, generations: int | None = None,
                             population: int | None = None) -> dict:
    """Return the best parameters, their score and the per-generation history."""
    generations = config["cmaes_generations"] if generations is None else generations
    population = config["cmaes_population"] if population is None else population
    warn_if_stub(config)

    controller = make_sine_controller(config, len(ACTION_NAMES), np.random.default_rng(config["seed"]))
    env = make_env(design, config)
    seeds = episode_seeds(config, config["cmaes_episodes_per_candidate"])

    def score(parameters) -> float:
        controller.set_parameters(parameters)
        return float(np.mean([run_open_loop_episode(env, controller, s) for s in seeds]))

    # cma treats seed 0 as "seed from the clock", so the configured seed is shifted by one.
    strategy = cma.CMAEvolutionStrategy(
        controller.get_parameters(), config["cmaes_initial_step"],
        {"popsize": population, "seed": config["seed"] + 1, "verbose": -9},
    )
    best_parameters, best_score, history = controller.get_parameters(), -np.inf, []
    for generation in range(generations):
        candidates = strategy.ask()
        scores = [score(c) for c in candidates]
        strategy.tell(candidates, [-s for s in scores])  # cma minimizes
        index = int(np.argmax(scores))
        if scores[index] > best_score:
            best_score, best_parameters = scores[index], np.array(candidates[index])
        history.append({"generation": generation, "best_score": float(max(scores)),
                        "mean_score": float(np.mean(scores))})
        LOG.info("CMA-ES controller generation %d: best %.6g, mean %.6g (%s)",
                 generation, max(scores), np.mean(scores), backend_label(config))
    env.close()
    return {
        "controller_type": config["sine_controller_type"],
        "best_parameters": [float(v) for v in best_parameters],
        "best_score": float(best_score),
        "history": history,
        "backend": backend_label(config),
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    arguments = common_arguments(__doc__.splitlines()[0]).parse_args()
    config = load_from_arguments(arguments)
    output = Path(arguments.output_directory)
    write_config_snapshot(output, config)
    result = optimize_sine_controller(FinDesign.from_config(config), config)
    write_json(output / "cmaes_control_result.json", result)


if __name__ == "__main__":
    main()
