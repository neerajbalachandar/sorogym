"""Animations and VTK output (Task 07 Part 6, tests 1 to 5). Test backend, not physics.

The episodes are short and small (8 sub-steps per cycle, 2 or 3 cycles, 320 × 192 pixels) so
that the tests run quickly; the code is the same as for the full animations.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from sorogym.backends.julia_test import LABEL, JuliaTestBackend
from sorogym.backends.stub import LABEL as STUB_LABEL
from sorogym.backends.stub import StubBackend
from sorogym.config import REPOSITORY_ROOT, load_config
from sorogym.design.fin import FinDesign
from sorogym.envs.fin_env import FinEnv
from sorogym.tasks import EfficiencyTask
from sorogym.visualize.animate import count_video_frames, write_episode_video
from sorogym.visualize.frames import EpisodeRenderer

TEST_CONFIG = REPOSITORY_ROOT / "configs" / "fin_test_animation.yaml"
SMALL = {"steps_per_cycle": 8, "test_wake_length_chords": 3.0, "animation_width_pixels": 320,
         "animation_height_pixels": 192, "cycles_per_episode": 3}


def record_episode(cycles=3, backend=None, evaluation=True, record=True, **overrides):
    config = load_config(TEST_CONFIG, overrides={**SMALL, "cycles_per_episode": cycles, **overrides})
    design = FinDesign.from_config(config)
    backend = JuliaTestBackend() if backend is None else backend
    env = FinEnv(design, EfficiencyTask(config), config, backend, evaluation=evaluation, record_snapshots=record)
    env.reset(seed=0)
    for cycle in range(cycles):
        env.step(np.array([0.5, 0.0, -0.5 + 0.5 * cycle], dtype=np.float32))
    return env, config


# Test 1 ---------------------------------------------------------------------------------
def test_frames_have_one_size_and_the_video_has_every_frame(tmp_path):
    env, config = record_episode(cycles=3)
    renderer = EpisodeRenderer(env.episode_snapshots, config["animation_width_pixels"], config["animation_height_pixels"])
    sizes = {frame.shape for frame in renderer.iter_frames()}
    expected = 3 * config["steps_per_cycle"]
    print(f"frame sizes {sizes}, frames {renderer.frame_count} (expected {expected})")
    assert sizes == {(config["animation_height_pixels"], config["animation_width_pixels"], 3)}
    assert renderer.frame_count == expected
    result = write_episode_video(env.episode_snapshots, config, tmp_path / "episode.mp4", gif_path=tmp_path / "episode.gif")
    read_back = count_video_frames(tmp_path / "episode.mp4")
    print(f"video {result}, frames read back with imageio {read_back}")
    assert read_back == expected
    assert result["frames"] == expected
    from PIL import Image

    with Image.open(tmp_path / "episode.gif") as gif:
        assert gif.n_frames == expected
        assert gif.size == (160, 96)  # animation_gif_scale 0.5


# Test 2 ---------------------------------------------------------------------------------
def test_axis_limits_and_colour_scale_fixed_over_the_episode():
    env, config = record_episode(cycles=3)
    renderer = EpisodeRenderer(env.episode_snapshots, config["animation_width_pixels"], config["animation_height_pixels"])
    renderer.draw(0)
    first = renderer.axis_state()
    renderer.draw(renderer.frame_count - 1)
    last = renderer.axis_state()
    print(f"first frame {first}")
    print(f"last frame {last}")
    assert first == last
    # The fixed limits hold every panel corner and every particle of the episode.
    (x_low, x_high), (z_low, z_high) = first["side"]
    for snapshot in env.episode_snapshots:
        points = np.concatenate([snapshot["panel_nodes"].reshape(-1, 3), snapshot["particle_positions"]])
        assert points[:, 0].min() >= x_low and points[:, 0].max() <= x_high
        assert points[:, 2].min() >= z_low and points[:, 2].max() <= z_high
    strengths = np.concatenate([s["particle_strengths"] for s in env.episode_snapshots])
    assert first["colour"][1] == pytest.approx(np.max(np.abs(strengths)))


# Test 3 ---------------------------------------------------------------------------------
class FakeBackend(JuliaTestBackend):
    """A backend whose label does not say "not physics" (for the watermark test only)."""

    def _snapshot_arrays(self) -> dict:
        arrays = dict(super()._snapshot_arrays())
        arrays["label"] = "fake backend for the watermark test"
        return arrays


@pytest.mark.parametrize(
    "backend_class, label, expected",
    [(JuliaTestBackend, LABEL, True), (StubBackend, STUB_LABEL, True), (FakeBackend, "fake backend for the watermark test", False)],
)
def test_watermark_for_backends_that_are_not_physics(backend_class, label, expected):
    env, config = record_episode(cycles=2, backend=FakeBackend() if backend_class is FakeBackend else None)
    # The stub backend has no snapshots(); its frames are drawn with its label (see the report).
    renderer = EpisodeRenderer(env.episode_snapshots, config["animation_width_pixels"], config["animation_height_pixels"],
                               label=STUB_LABEL if backend_class is StubBackend else None)
    with_mark = renderer.draw(0)
    print(f"{backend_class.__name__}: label '{renderer.label}', watermark {renderer.has_watermark}")
    assert renderer.label == label
    assert renderer.has_watermark is expected
    assert (renderer.watermark is not None) is expected
    if expected:
        assert renderer.watermark.get_text() == label
        renderer.watermark.set_visible(False)
        without_mark = renderer.draw(0)
        changed = float(np.mean(np.any(with_mark != without_mark, axis=2)))
        print(f"  fraction of pixels changed by the watermark {changed:.4f}")
        assert changed > 0.01


def test_recording_with_a_backend_without_snapshots_is_an_error():
    config = load_config(TEST_CONFIG, overrides={**SMALL, "backend": "stub"})
    with pytest.raises(ValueError, match="has no snapshots"):
        FinEnv(FinDesign.from_config(config), EfficiencyTask(config), config, StubBackend(), record_snapshots=True)


# Test 4 ---------------------------------------------------------------------------------
def read_legacy_vtk(path: Path) -> dict:
    """Small reader of the legacy VTK files of Output.jl: header and section counts."""
    lines = path.read_text().splitlines()
    result = {"version": lines[0], "title": lines[1], "format": lines[2], "dataset": lines[3]}
    k = 4
    while k < len(lines):
        words = lines[k].split()
        if words[0] == "POINTS":
            n = int(words[1])
            result["points"] = np.array([[float(v) for v in lines[k + 1 + p].split()] for p in range(n)]).reshape(n, 3)
            k += n + 1
        elif words[0] in ("POLYGONS", "VERTICES"):
            n, total = int(words[1]), int(words[2])
            cells = [[int(v) for v in lines[k + 1 + p].split()] for p in range(n)]
            assert sum(len(c) for c in cells) == total
            result[words[0].lower()] = cells
            k += n + 1
        elif words[0] in ("CELL_DATA", "POINT_DATA"):
            result[words[0].lower()] = int(words[1])
            k += 1
        elif words[0] == "SCALARS":
            count = result.get("point_data", result.get("cell_data"))
            assert lines[k + 1] == "LOOKUP_TABLE default"
            result[words[1]] = np.array([float(v) for v in lines[k + 2:k + 2 + count]])
            k += count + 2
        else:
            raise AssertionError(f"unexpected line '{lines[k]}' in {path}")
    return result


def test_vtk_series_parses_and_matches_the_snapshots(tmp_path):
    backend = JuliaTestBackend()
    backend.set_vtk_directory(tmp_path / "vtk")
    env, config = record_episode(cycles=2, backend=backend, write_vtk_during_evaluation=True)
    directory = tmp_path / "vtk"
    nc, ns = config["lattice_chordwise_panels"], config["lattice_spanwise_panels"]
    fin_files = sorted(directory.glob("fin_*.vtk"))
    particle_files = sorted(directory.glob("particles_*.vtk"))
    total = 2 * config["steps_per_cycle"]
    print(f"{len(fin_files)} fin files, {len(particle_files)} particle files, expected {total} each")
    assert [f.name for f in fin_files] == [f"fin_{k:04d}.vtk" for k in range(total)]
    assert [f.name for f in particle_files] == [f"particles_{k:04d}.vtk" for k in range(total)]
    k = 0
    for snapshot in env.episode_snapshots:
        for n in range(len(snapshot["times"])):
            fin = read_legacy_vtk(fin_files[k])
            assert fin["version"] == "# vtk DataFile Version 3.0" and fin["format"] == "ASCII"
            assert fin["dataset"] == "DATASET POLYDATA" and LABEL in fin["title"]
            assert fin["points"].shape == ((nc + 1) * (ns + 1), 3)
            assert len(fin["polygons"]) == nc * ns and fin["cell_data"] == nc * ns
            assert np.array_equal(fin["points"], snapshot["panel_nodes"][n].transpose(1, 0, 2).reshape(-1, 3))
            assert np.array_equal(fin["ring_strength"], snapshot["ring_strengths"][n].T.reshape(-1))
            particles = read_legacy_vtk(particle_files[k])
            start, stop = int(snapshot["particle_offsets"][n]), int(snapshot["particle_offsets"][n + 1])
            assert particles["points"].shape == (stop - start, 3) and particles["point_data"] == stop - start
            assert len(particles["vertices"]) == stop - start
            assert np.array_equal(particles["strength"], snapshot["particle_strengths"][start:stop])
            assert np.array_equal(particles["release_time"], snapshot["particle_release_times"][start:stop])
            k += 1
    series = (directory / "fin.vtk.series").read_text()
    assert series.count('"name"') == total and '"fin_0015.vtk"' in series
    readme = (directory / "README.txt").read_text()
    assert LABEL in readme and "ParaView" in readme


def test_no_vtk_outside_evaluation_episodes(tmp_path):
    backend = JuliaTestBackend()
    backend.set_vtk_directory(tmp_path / "vtk")
    record_episode(cycles=1, backend=backend, evaluation=False, write_vtk_during_evaluation=True)
    assert not (tmp_path / "vtk").exists()


# Test 5 ---------------------------------------------------------------------------------
class CountingBackend(JuliaTestBackend):
    def __init__(self):
        super().__init__()
        self.snapshot_calls = 0

    def snapshots(self):
        self.snapshot_calls += 1
        return super().snapshots()


@pytest.mark.parametrize("record", [False, True])
def test_step_calls_snapshots_only_when_recording(record):
    backend = CountingBackend()
    env, _ = record_episode(cycles=3, backend=backend, record=record)
    print(f"recording {record}: snapshots() called {backend.snapshot_calls} times, "
          f"{len(env.episode_snapshots)} cycles kept")
    assert backend.snapshot_calls == (3 if record else 0)
    assert len(env.episode_snapshots) == (3 if record else 0)
