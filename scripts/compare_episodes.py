"""Side-by-side video of two or three evaluation runs (Task 08 Part 2).

    .venv/bin/python scripts/compare_episodes.py --runs <dir1> <dir2> [<dir3>] --output <name>.mp4 [--episode 0]

Each run folder is one written by ``scripts/evaluate.py`` with recorded snapshots (it holds
``run_manifest.yaml`` and ``snapshots_episode_NNNN.npz``). The runs share axis limits, colour
scale and time (``sorogym.visualize.compare``); each panel is titled with its design and
controller from the run's manifest, and the watermark of Task 07 applies. Frame rate and size
come from the first run's configuration (``animation_frames_per_second``,
``animation_width_pixels``, ``animation_height_pixels``).
"""

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

import yaml


def describe_controller(controller: dict, actions) -> str:
    name = controller.get("name", "unknown")
    if name == "constant" and actions:
        heave, frequency, stiffness = actions[0]
        return (f"constant: heave amplitude {heave:.4g} metre, frequency {frequency:.4g} hertz, "
                f"stiffness {stiffness:.4g} newton metre per radian")
    if name == "ppo":
        return f"ppo: {Path(controller.get('checkpoint', '')).name}"
    return name


def describe_design(design: dict) -> str:
    return (f"chord {design['chord']:.4g} metre, span {design['span']:.4g} metre, pivot {design['pivot_position']:.4g} metre, "
            f"mass {design['fin_mass']:.4g} kilogram, joint damping {design['joint_damping']:.4g}")


def first_actions(run: Path, episode: int):
    import csv

    with open(run / "cycles.csv", encoding="utf-8") as handle:
        rows = [r for r in csv.DictReader(handle) if int(r["episode"]) == episode]
    return [(float(r["heave_amplitude"]), float(r["frequency"]), float(r["spring_stiffness"])) for r in rows]


def main(argv=None) -> dict:
    parser = argparse.ArgumentParser(description="Side-by-side video of evaluation runs (Task 08).")
    parser.add_argument("--runs", nargs="+", required=True, help="two or three run folders of evaluate.py")
    parser.add_argument("--output", required=True, help="MP4 file to write")
    parser.add_argument("--episode", type=int, default=0, help="episode of each run (default 0)")
    arguments = parser.parse_args(argv)
    if not 2 <= len(arguments.runs) <= 3:
        parser.error("give two or three run folders")

    from sorogym.visualize.animate import count_video_frames, write_mp4
    from sorogym.visualize.compare import ComparisonRenderer
    from sorogym.visualize.episode_io import load_episode_snapshots

    runs, sources = [], []
    for folder in map(Path, arguments.runs):
        manifest = yaml.safe_load((folder / "run_manifest.yaml").read_text(encoding="utf-8"))
        snapshot_file = folder / f"snapshots_episode_{arguments.episode:04d}.npz"
        if not snapshot_file.exists():
            raise SystemExit(f"{snapshot_file} does not exist: the run recorded no snapshots")
        # Wrapped to short lines, so that the titles of two or three columns do not run into each other.
        width = 75 if len(arguments.runs) == 2 else 52
        title = "\n".join([folder.name,
                           textwrap.fill(describe_controller(manifest['controller'], first_actions(folder, arguments.episode)), width),
                           textwrap.fill("design: " + describe_design(manifest['design']), width)])
        runs.append({"title": title, "label": manifest.get("label", ""), "snapshots": load_episode_snapshots(snapshot_file)})
        sources.append({"run": str(folder), "run_id": manifest.get("run_id"), "label": manifest.get("label"),
                        "frames": sum(len(s["times"]) for s in runs[-1]["snapshots"])})
    config = yaml.safe_load((Path(arguments.runs[0]) / "run_manifest.yaml").read_text(encoding="utf-8"))["configuration"]
    renderer = ComparisonRenderer(runs, config["animation_width_pixels"], config["animation_height_pixels"])
    scales = renderer.colour_scales()
    try:
        frames = write_mp4(renderer.iter_frames(), arguments.output, float(config["animation_frames_per_second"]))
    finally:
        renderer.close()
    result = {"command": " ".join(sys.argv), "output": arguments.output, "frames": frames,
              "frames_read_back": count_video_frames(arguments.output),
              "longest_run_frames": max(s["frames"] for s in sources), "colour_scales": [list(s) for s in scales],
              "watermark": renderer.has_watermark, "label": renderer.label, "runs": sources,
              "bytes": Path(arguments.output).stat().st_size}
    print(yaml.safe_dump(result, sort_keys=False, default_flow_style=None))
    return result


if __name__ == "__main__":
    main()
