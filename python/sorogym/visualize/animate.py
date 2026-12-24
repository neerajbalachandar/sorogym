"""Videos of an episode (Task 07 Part 2).

``write_episode_video`` draws every snapshot of a recorded episode (``EpisodeRenderer``) and
writes an MP4 file with ``imageio`` and ``imageio-ffmpeg`` (H.264, yuv420p), and optionally a
GIF at reduced size for quick viewing. Frames per second, resolution and the GIF scale come
from the configuration (``animation_frames_per_second``, ``animation_width_pixels``,
``animation_height_pixels``, ``animation_gif_scale``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import imageio.v2 as imageio
import numpy as np
from PIL import Image

from sorogym.visualize.frames import EpisodeRenderer


def _writer(path: Path, fps: float):
    # macro_block_size 2: the size is kept as it is (it must be even for yuv420p); the
    # default of 16 would rescale frames whose size is not a multiple of 16.
    return imageio.get_writer(str(path), format="FFMPEG", mode="I", fps=fps, codec="libx264",
                              pixelformat="yuv420p", macro_block_size=2, quality=8)


def write_mp4(frames: Iterable[np.ndarray], path, fps: float) -> int:
    """Writes frames (height × width × 3, unsigned 8-bit, all the same size) to an MP4 file and
    returns their number."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    size = None
    with _writer(path, fps) as writer:
        for frame in frames:
            if size is None:
                size = frame.shape
            elif frame.shape != size:
                raise ValueError(f"frame {count} has size {frame.shape}, the first frame {size}")
            writer.append_data(frame)
            count += 1
    return count


def reduced(frame: np.ndarray, scale: float) -> np.ndarray:
    """A frame scaled by ``scale`` (Lanczos), with even sides."""
    height, width = frame.shape[:2]
    size = (max(2, int(round(width * scale / 2)) * 2), max(2, int(round(height * scale / 2)) * 2))
    return np.asarray(Image.fromarray(frame).resize(size, Image.LANCZOS))


def write_gif(frames: Iterable[np.ndarray], path, fps: float, scale: float) -> int:
    """Writes frames, reduced by ``scale``, to a looping GIF and returns their number."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    images = [Image.fromarray(reduced(frame, scale)) for frame in frames]
    if not images:
        raise ValueError("no frames to write")
    images[0].save(path, save_all=True, append_images=images[1:], duration=int(round(1000.0 / fps)),
                   loop=0, optimize=False)
    return len(images)


def write_episode_video(episode_snapshots: list[dict], config: dict, mp4_path, gif_path=None,
                        label: str | None = None) -> dict:
    """Draws an episode and writes the MP4 file (and the GIF if ``gif_path`` is given).
    Returns the frame count, frame size and paths."""
    renderer = EpisodeRenderer(episode_snapshots, config["animation_width_pixels"],
                               config["animation_height_pixels"], label=label)
    fps = float(config["animation_frames_per_second"])
    gif_frames: list[np.ndarray] = []
    size: list[tuple] = []

    def frames():
        for frame in renderer.iter_frames():
            if not size:
                size.append(frame.shape)
            if gif_path is not None:
                gif_frames.append(reduced(frame, float(config["animation_gif_scale"])))
            yield frame

    try:
        count = write_mp4(frames(), mp4_path, fps)
    finally:
        renderer.close()
    result = {"frames": count, "frame_size": size[0] if size else None, "mp4": str(mp4_path),
              "frames_per_second": fps, "label": renderer.label, "watermark": renderer.has_watermark}
    if gif_path is not None:
        write_gif(gif_frames, gif_path, fps, scale=1.0)  # already reduced
        result["gif"] = str(gif_path)
    return result


def count_video_frames(path) -> int:
    """Number of frames in a video file, by reading every frame back with imageio."""
    reader = imageio.get_reader(str(path), format="FFMPEG")
    try:
        return sum(1 for _ in reader)
    finally:
        reader.close()
