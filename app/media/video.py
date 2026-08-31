from __future__ import annotations

import asyncio
from pathlib import Path


class VideoProcessingError(RuntimeError):
    pass


async def extract_representative_frames(video: Path, output_dir: Path, count: int, limit_seconds: int) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    duration = await _duration(video, limit_seconds)
    interval = max(duration / (count + 1), 0.5)
    pattern = output_dir / "frame-%02d.jpg"
    command = (
        "ffmpeg", "-v", "error", "-nostdin", "-threads", "1", "-i", str(video),
        "-vf", f"fps=1/{interval:.3f},scale='min(1280,iw)':-2", "-frames:v", str(count),
        "-q:v", "3", str(pattern),
    )
    await _run(command, limit_seconds)
    frames = sorted(output_dir.glob("frame-*.jpg"))
    if not frames:
        raise VideoProcessingError("No frames extracted from video")
    return frames


async def _duration(video: Path, limit_seconds: int) -> float:
    command = ("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(video))
    output = await _run(command, limit_seconds)
    try:
        return max(float(output.strip()), 1.0)
    except ValueError as exc:
        raise VideoProcessingError("Cannot determine video duration") from exc


async def _run(command: tuple[str, ...], limit_seconds: int) -> str:
    process = await asyncio.create_subprocess_exec(*command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=limit_seconds)
    except TimeoutError:
        process.kill()
        await process.wait()
        raise VideoProcessingError("Video processing timed out") from None
    if process.returncode:
        raise VideoProcessingError(stderr.decode(errors="replace")[-500:])
    return stdout.decode(errors="replace")
