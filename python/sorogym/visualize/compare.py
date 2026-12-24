"""Side-by-side video of two or three evaluation runs (Task 08 Part 2).

``ComparisonRenderer`` puts the recorded episodes of two or three runs in one frame, one
column per run: a side view (fin, pivot, heave path and particles coloured by strength) and,
below it, the pitch angle and the force across the stream against time. The runs share:
- the axis limits (from all snapshots of all runs) and the colour scale (the largest particle
  strength of all runs);
- the time: frame k shows, in every run, the last snapshot at or before the time of snapshot
  k of the longest run; a shorter run keeps its last snapshot. The video therefore has the
  frame count of the longest run.

Each column is titled with its run's design and controller. The watermark of Task 07 (the
label, when it says "not physics") is drawn across the frame if any run carries such a label.
"""

from __future__ import annotations

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import TwoSlopeNorm
from matplotlib.figure import Figure

from sorogym.visualize.frames import DPI, NOT_PHYSICS, _equal_scale_limits, _padded


def _flatten(episode: list[dict]):
    """Per-frame references (cycle, sub-step) and the concatenated series of one episode."""
    frames = [(k, n) for k, s in enumerate(episode) for n in range(len(s["times"]))]
    series = {name: np.concatenate([np.asarray(s[name], dtype=float) for s in episode])
              for name in ("times", "heave", "pitch", "force_across_stream")}
    return frames, series


class ComparisonRenderer:
    """``runs``: a list of 2 or 3 dictionaries with ``title`` (text) and ``snapshots`` (the
    recorded episode, a list of per-cycle snapshot dictionaries), and optionally ``label``."""

    def __init__(self, runs: list[dict], width_pixels: int, height_pixels: int):
        if not 2 <= len(runs) <= 3:
            raise ValueError(f"two or three runs can be compared, got {len(runs)}")
        if width_pixels % 2 or height_pixels % 2:
            raise ValueError(f"frame size must be even for the video encoder, got {width_pixels} × {height_pixels}")
        self.runs = runs
        self.width_pixels, self.height_pixels = int(width_pixels), int(height_pixels)
        self.flat = [_flatten(run["snapshots"]) for run in runs]
        longest = int(np.argmax([len(frames) for frames, _ in self.flat]))
        self.clock = self.flat[longest][1]["times"]
        labels = [str(run.get("label") or run["snapshots"][0].get("label", "")) for run in runs]
        marked = [label for label in labels if NOT_PHYSICS in label]
        self.label = marked[0] if marked else ""
        self.has_watermark = bool(marked)

        # Shared limits and colour scale from every snapshot of every run.
        nodes, strengths, chords = [], [], []
        for run in runs:
            for s in run["snapshots"]:
                nodes.append(np.asarray(s["panel_nodes"], dtype=float).reshape(-1, 3))
                if len(s["particle_positions"]):
                    nodes.append(np.asarray(s["particle_positions"], dtype=float))
                strengths.append(np.asarray(s["particle_strengths"], dtype=float))
            outline = np.asarray(run["snapshots"][0]["fin_outline"][0], dtype=float)
            chords.append(float(np.hypot(*(outline[-1] - outline[0]))))
        points = np.concatenate(nodes)
        pad = 0.25 * max(chords)
        self.side_x = _padded(points[:, 0].min(), points[:, 0].max(), pad)
        self.side_z = _padded(points[:, 2].min(), points[:, 2].max(), pad)
        strengths = np.concatenate(strengths)
        limit = float(np.max(np.abs(strengths))) if len(strengths) else 0.0
        self.colour_limit = limit if limit > 0.0 else 1e-12
        self.trace_limits = {}
        for name in ("pitch", "force_across_stream"):
            values = np.concatenate([series[name] for _, series in self.flat])
            span = float(values.max() - values.min())
            margin = 0.08 * span if span > 0 else max(abs(float(values.max())), 1e-12) * 0.1
            self.trace_limits[name] = (float(values.min()) - margin, float(values.max()) + margin)
        heave = np.concatenate([series["heave"] for _, series in self.flat])
        self.heave_range = (float(heave.min()), float(heave.max()))
        self.time_range = (0.0, float(max(series["times"].max() for _, series in self.flat)))
        self._build_figure()

    @property
    def frame_count(self) -> int:
        return len(self.clock)

    def _build_figure(self) -> None:
        figure = Figure(figsize=(self.width_pixels / DPI, self.height_pixels / DPI), dpi=DPI)
        self.figure = figure
        self.canvas = FigureCanvasAgg(figure)
        columns = len(self.runs)
        grid = figure.add_gridspec(3, columns, height_ratios=[1.6, 0.8, 0.8], left=0.06, right=0.9,
                                   bottom=0.07, top=0.8, hspace=0.55, wspace=0.25)
        self.columns = []
        self.norms = []
        for c, run in enumerate(self.runs):
            norm = TwoSlopeNorm(vcenter=0.0, vmin=-self.colour_limit, vmax=self.colour_limit)
            side = figure.add_subplot(grid[0, c])
            x_limits, z_limits = _equal_scale_limits(side, self.side_x, self.side_z, self.width_pixels, self.height_pixels)
            side.set_xlim(*x_limits)
            side.set_ylim(*z_limits)
            side.set_autoscale_on(False)
            side.plot([0.0, 0.0], self.heave_range, color="0.6", linewidth=1.0, alpha=0.5, zorder=1)
            particles = side.scatter(np.zeros(0), np.zeros(0), c=np.zeros(0), s=4, cmap="RdBu_r", norm=norm,
                                     linewidths=0, zorder=2)
            (fin,) = side.plot([], [], color="black", linewidth=3.5, solid_capstyle="round", zorder=3)
            (pivot,) = side.plot([], [], marker="o", markersize=5, color="tab:orange", markeredgecolor="black",
                                 linestyle="none", zorder=4)
            side.set_title(run["title"], fontsize=7)
            side.set_xlabel("streamwise position x (metre)", fontsize=7)
            side.set_ylabel("position across the stream z (metre)", fontsize=7)
            side.tick_params(labelsize=6)
            traces = []
            for row, (name, title) in enumerate((("pitch", "pitch angle (radian)"),
                                                 ("force_across_stream", "force across the stream (newton)")), start=1):
                axis = figure.add_subplot(grid[row, c])
                axis.set_xlim(*self.time_range)
                axis.set_ylim(*self.trace_limits[name])
                axis.set_autoscale_on(False)
                series = self.flat[c][1]
                axis.plot(series["times"], series[name], color="0.8", linewidth=1.0)
                (past,) = axis.plot([], [], color="tab:blue", linewidth=1.2)
                (marker,) = axis.plot([], [], marker="o", markersize=4, color="tab:red", linestyle="none")
                axis.set_title(title, fontsize=7)
                axis.set_xlabel("time (second)", fontsize=6)
                axis.tick_params(labelsize=6)
                traces.append((name, past, marker))
            self.columns.append({"side": side, "particles": particles, "fin": fin, "pivot": pivot, "traces": traces})
            self.norms.append(norm)
        bar_axis = figure.add_axes([0.925, 0.45, 0.012, 0.4])
        colourbar = figure.colorbar(self.columns[0]["particles"], cax=bar_axis)
        colourbar.set_label("particle strength (square metre per second)", fontsize=7)
        colourbar.ax.tick_params(labelsize=6)
        self.title = figure.suptitle("", fontsize=10)
        self.watermark = None
        if self.has_watermark:
            self.watermark = figure.text(0.5, 0.5, self.label, fontsize=56, color="0.35", alpha=0.18,
                                         rotation=18, ha="center", va="center", zorder=100)

    def colour_scales(self) -> list[tuple[float, float]]:
        """(minimum, maximum) of the colour scale of every panel (for the tests)."""
        return [(c["particles"].norm.vmin, c["particles"].norm.vmax) for c in self.columns]

    def draw(self, index: int) -> np.ndarray:
        t = float(self.clock[index])
        for c, run in enumerate(self.runs):
            frames, series = self.flat[c]
            position = int(np.searchsorted(series["times"], t, side="right")) - 1
            position = min(max(position, 0), len(frames) - 1)
            k, n = frames[position]
            snapshot = run["snapshots"][k]
            column = self.columns[c]
            outline = np.asarray(snapshot["fin_outline"][n], dtype=float)
            column["fin"].set_data(outline[[0, 2], 0], outline[[0, 2], 1])
            column["pivot"].set_data([outline[1, 0]], [outline[1, 1]])
            offsets = snapshot["particle_offsets"]
            part = slice(int(offsets[n]), int(offsets[n + 1]))
            positions = np.asarray(snapshot["particle_positions"][part], dtype=float)
            column["particles"].set_offsets(positions[:, [0, 2]] if len(positions) else np.zeros((0, 2)))
            column["particles"].set_array(np.asarray(snapshot["particle_strengths"][part], dtype=float))
            for name, past, marker in column["traces"]:
                past.set_data(series["times"][:position + 1], series[name][:position + 1])
                marker.set_data([series["times"][position]], [series[name][position]])
        self.title.set_text(f"time {t:.3f} second; {len(self.runs)} runs side by side, shared axes, colour scale and time")
        self.canvas.draw()
        return np.asarray(self.canvas.buffer_rgba())[..., :3].copy()

    def iter_frames(self):
        for index in range(self.frame_count):
            yield self.draw(index)

    def close(self) -> None:
        self.figure.clear()
