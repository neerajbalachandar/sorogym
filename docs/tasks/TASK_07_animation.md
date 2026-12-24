# Task 07: animations and ParaView output

Put this file in `docs/tasks/` and tell Claude Code:
"Read CLAUDE.md, then do docs/tasks/TASK_07_animation.md."
All rules of CLAUDE.md hold. Do this only after Task 06 is reported.

## Purpose

Smooth, readable animations of an episode, with many frames per flapping cycle,
plus a time series that ParaView plays as an animation. Built and checked with
the test backend of Task 06. The same code is used unchanged once the real
backend exists.

## Part 1: snapshot recording in `FinEnv`

- Add a constructor argument `record_snapshots: bool = False`. When on, each
  `step` calls the backend's `snapshots()` and keeps them for the episode.
  Backends without `snapshots()` raise a clear error if it is switched on.
- `render()` with `render_mode="rgb_array"` keeps working as now, returning one
  frame per cycle, so `RecordVideo` still works.
- When recording is off, nothing extra is computed or stored.

## Part 2: `python/sorogym/visualize/`

**`frames.py`** draws one frame from one snapshot, with matplotlib's Agg canvas
as the current renderer does. The layout:

1. **Side view (x–z), the large panel:**
   - the fin as a thick line, rotated about the pivot;
   - the pivot as a marker, and the heave path of the pivot as a faint vertical line;
   - particles coloured by strength on a diverging colour map, red positive and blue negative.
2. **Top view (x–y), a smaller panel:** the fin's outline seen from above, and the
   particles.
3. **Time traces within the episode:** heave, pitch angle, force across the
   stream and streamwise force, with a moving marker at the current time.
4. **A title line:** time, cycle number, heave amplitude, frequency and stiffness of
   the current cycle.
5. **A watermark** `test backend, not physics` across the frame whenever the
   backend is `stub` or `julia_test`.

The axes limits and the colour scale are **fixed for the whole episode**, so the
picture does not jump. Make a first pass over all snapshots to set them, then
draw. Units go in the axis labels, in full words.

**`animate.py`** writes an episode's frames to:
- an MP4 file, using `imageio` with `imageio-ffmpeg` (already installed with
  `moviepy`; pin both explicitly in `requirements.txt` and `pyproject.toml`);
- optionally a GIF, at reduced size, for quick viewing.

Frames per second and resolution come from the configuration.

## Part 3: VTK time series for ParaView (`Output.jl`, CLAUDE.md section 4.1 item 10)

- Write legacy VTK files by hand. Do not add a Julia dependency for this.
- One file set per snapshot, numbered so that ParaView groups them as a time
  series:
  - `fin_0000.vtk`: the lattice panels as quads, with the ring strength as cell
    data;
  - `particles_0000.vtk`: points with strength and release time as point data.
- A small `README.txt` in the output folder says how to open the series in
  ParaView, and that the test backend's output is not physics.
- Called from Python when `write_vtk_during_evaluation` is true and the episode
  is an evaluation episode, through the backend. The test backend now supports
  it.

## Part 4: script `scripts/animate_episode.py`

```bash
python scripts/animate_episode.py --config configs/fin_test_animation.yaml \
    --controller constant|sine --cycles 6 --output docs/media/<name>.mp4 [--gif] [--vtk]
```

It runs one evaluation episode with recording on, then writes the video and, if
asked, the GIF and the VTK series.

## Part 5: three test animations

Make these with the test backend, and save them in `docs/media/`:

1. `test_prescribed_pitch.mp4`: prescribed pitch, constant action, 6 cycles.
2. `test_oscillator_stiffness.mp4`: oscillator mode, a sine controller that
   changes the stiffness between cycles, 8 cycles.
3. `test_gust.mp4`: as 1, with a gust switched on.

Also make one VTK series of case 1 in `docs/media/vtk_test_prescribed_pitch/`.
Ask the user before committing any media file larger than 5 MB.

## Part 6: tests

1. Every frame of an episode has the same size, and the video file has the
   expected number of frames (read it back with `imageio`).
2. Axis limits and the colour scale are the same in the first and last frame.
3. The watermark is present for the test and stub backends, and absent for a
   backend whose label does not say "not physics" (use a small fake backend in
   the test).
4. Each VTK file parses: the header, the point and cell counts match the
   snapshot, and the series numbering is continuous.
5. With recording off, `step` does not call `snapshots()`.

## Part 7: report

Update `docs/CHANGES_REPORT.md` and the CLAUDE.md update log, listing the media
files with sizes, and save the test output to `docs/test_logs/task07_animation.txt`.
Do not start Task 08.
