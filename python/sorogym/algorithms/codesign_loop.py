# Structure adapted from Evolution Gym, examples/ga/run.py and examples/bo/run.py
# (https://github.com/EvolutionGym/evogym, commit f63c649).
# Copyright (c) 2022 jagdeepsb
#
# MIT License
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
# Changed for SoRoGym: only the outer-loop structure is kept (propose designs, train a
# controller for each, score it, keep the best, record everything). The genetic
# algorithm and Bayesian optimization over voxel bodies are replaced by CMA-ES over the
# normalized FinDesignSpace vector; the inner loop is SoRoGym's CMA-ES sine controller
# or stable-baselines3 PPO instead of EvoGym's PPO. No EvoGym code is copied.
"""Co-design baseline: outer CMA-ES over fin designs, inner controller optimization.

Every design is recorded in <output>/codesign_records.jsonl with its parameters, its
controller (sine parameters, or the path of the PPO model) and its score. Designs that
break FinDesign's consistency checks are recorded as not valid and are not simulated;
CMA-ES receives a penalty value of 1e12 for them. Usage:

    python -m sorogym.algorithms.codesign_loop --output-directory results/codesign [--set key=value ...]
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import cma
import numpy as np

from sorogym.algorithms.common import (
    LOG, backend_label, common_arguments, load_from_arguments, warn_if_stub,
    write_config_snapshot, write_json,
)
from sorogym.design.fin import FinDesignSpace

INVALID_DESIGN_PENALTY = 1e12


def _inner_loop(design, config: dict, output_directory: Path, index: int) -> dict:
    if config["codesign_inner_loop"] == "cmaes":
        from sorogym.algorithms.cmaes_control import optimize_sine_controller

        result = optimize_sine_controller(design, config)
        return {"score": result["best_score"],
                "controller": {"type": f"sine ({result['controller_type']})",
                               "parameters": result["best_parameters"]}}
    from sorogym.algorithms.ppo_train import train_ppo

    result = train_ppo(design, config, save_path=output_directory / f"design_{index:04d}_ppo")
    return {"score": result["mean_return"],
            "controller": {"type": "ppo", "model_path": result["model_path"]}}


def run_codesign(config: dict, output_directory: str | Path, generations: int | None = None,
                 population: int | None = None) -> list[dict]:
    generations = config["codesign_generations"] if generations is None else generations
    population = config["codesign_population"] if population is None else population
    output_directory = Path(output_directory)
    write_config_snapshot(output_directory, config)
    warn_if_stub(config)

    space = FinDesignSpace.from_config(config)
    strategy = cma.CMAEvolutionStrategy(
        np.full(space.size, 0.5), config["codesign_initial_step"],
        {"popsize": population, "seed": config["seed"] + 1, "bounds": [0.0, 1.0], "verbose": -9},
    )
    records, best = [], None
    records_path = output_directory / "codesign_records.jsonl"
    records_path.unlink(missing_ok=True)
    for generation in range(generations):
        candidates = strategy.ask()
        values = []
        for unit_vector in candidates:
            design = space.from_vector(space.denormalize(np.clip(unit_vector, 0.0, 1.0)))
            record = {"index": len(records), "generation": generation, "design": design.to_dict(),
                      "valid": space.is_valid(design), "inner_loop": config["codesign_inner_loop"],
                      "backend": backend_label(config)}
            if record["valid"]:
                record.update(_inner_loop(design, config, output_directory, record["index"]))
                values.append(-record["score"])  # cma minimizes
                if best is None or record["score"] > best["score"]:
                    best = record
            else:
                record.update({"score": None, "controller": None, "problems": design.problems()})
                values.append(INVALID_DESIGN_PENALTY)
            records.append(record)
            with open(records_path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(record) + "\n")
            LOG.info("design %d (generation %d): valid %s, score %s (%s)", record["index"],
                     generation, record["valid"], record["score"], backend_label(config))
        strategy.tell(candidates, values)
    write_json(output_directory / "codesign_best.json", best)
    return records


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    arguments = common_arguments(__doc__.splitlines()[0]).parse_args()
    run_codesign(load_from_arguments(arguments), arguments.output_directory)


if __name__ == "__main__":
    main()
