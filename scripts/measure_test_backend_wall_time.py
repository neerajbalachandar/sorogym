"""Wall time per cycle of the Julia test backend (Task 06 Part 5). Test backend, not physics.

    .venv/bin/python scripts/measure_test_backend_wall_time.py \
        --config configs/fin_test_animation.yaml --cycles 30 --output docs/test_logs/task06_wall_time.txt

Runs the backend alone (no environment, no rendering) with the configuration's values and the
constant action at the middle of the action bounds, in both pitch modes, and writes the time
to start Julia and load the package, the first cycle (which includes Julia's compilation) and
the later cycles.
"""

from __future__ import annotations

import argparse
import os
import platform
import statistics
import time
from pathlib import Path

started = time.perf_counter()
import juliacall  # noqa: E402,F401  (before torch; starts Julia)

julia_start_seconds = time.perf_counter() - started

from sorogym import bridge  # noqa: E402
from sorogym.backends import make_backend  # noqa: E402
from sorogym.config import load_config  # noqa: E402
from sorogym.design.fin import FinDesign  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", required=True)
    parser.add_argument("--cycles", type=int, default=30)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()

    lines = ["Wall time of the Julia test backend (test backend, not physics)", ""]
    load_started = time.perf_counter()
    bridge.load_solver()
    package_seconds = time.perf_counter() - load_started
    lines += [
        f"command: python scripts/measure_test_backend_wall_time.py --config {arguments.config} "
        f"--cycles {arguments.cycles} --output {arguments.output}",
        f"machine: {platform.machine()}, {os.cpu_count()} logical processors",
        f"Julia {bridge.julia_version()} through juliacall; Python {platform.python_version()}",
        f"start of Julia (import juliacall): {julia_start_seconds:.3f} second",
        f"activation of julia/SoRoGymSolver and 'using SoRoGymSolver': {package_seconds:.3f} second",
        "",
    ]
    for mode in ("prescribed", "oscillator"):
        config = load_config(arguments.config, overrides={"test_pitch_mode": mode})
        design = FinDesign.from_config(config)
        heave = 0.5 * (config["heave_amplitude_minimum"] + config["heave_amplitude_maximum"])
        frequency = 0.5 * (config["frequency_minimum"] + config["frequency_maximum"])
        stiffness = 0.5 * (design.spring_stiffness_minimum + design.spring_stiffness_maximum)
        backend = make_backend("julia_test")
        backend.create(design, config)
        backend.reset(0)
        for _ in range(arguments.cycles):
            backend.run_cycle(heave, frequency, stiffness, {})
        times = backend.cycle_wall_seconds
        later = times[1:]
        particles = int(backend.snapshots()["particle_offsets"][-1] - backend.snapshots()["particle_offsets"][-2])
        lines += [
            f"pitch mode {mode}: {config['lattice_chordwise_panels']} chordwise by "
            f"{config['lattice_spanwise_panels']} spanwise panels, {config['steps_per_cycle']} sub-steps per cycle, "
            f"heave amplitude {heave} metre, frequency {frequency} hertz, stiffness {stiffness} newton metre per radian",
            f"  first cycle (includes compilation): {times[0] * 1000:.2f} millisecond",
            f"  cycles 2 to {len(times)}: mean {statistics.mean(later) * 1000:.2f}, median "
            f"{statistics.median(later) * 1000:.2f}, smallest {min(later) * 1000:.2f}, largest "
            f"{max(later) * 1000:.2f} millisecond per cycle",
            f"  particles in the last snapshot: {particles}",
            "",
        ]
    text = "\n".join(lines)
    Path(arguments.output).parent.mkdir(parents=True, exist_ok=True)
    Path(arguments.output).write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
