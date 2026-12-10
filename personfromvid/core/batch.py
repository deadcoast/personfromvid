"""Discover video inputs and plan isolated output directories without side effects."""

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

from ..utils.exceptions import ValidationError
from ..utils.validation import SUPPORTED_VIDEO_EXTENSIONS

DEFAULT_OUTPUT_FOLDER = "output"


@dataclass(frozen=True)
class VideoJob:
    """One source video and its destination."""

    video_path: Path
    output_directory: Path


def _raise_walk_error(error: OSError) -> None:
    raise error


def _directory_videos(directory: Path, recursive: bool, output_dir: Path | None) -> Iterator[Path]:
    """Walk deterministically, excluding generated outputs and directory links."""
    visited = set()
    for current, directories, files in os.walk(
        directory, topdown=True, onerror=_raise_walk_error, followlinks=False
    ):
        current_path = Path(current).resolve()
        if current_path in visited:
            directories[:] = []
            continue
        visited.add(current_path)
        directories[:] = sorted(
            (
                name
                for name in directories
                if recursive
                and name.casefold() != DEFAULT_OUTPUT_FOLDER
                and not (current_path / name).is_symlink()
                and (current_path / name).resolve() != output_dir
            ),
            key=str.casefold,
        )
        for name in sorted(files, key=str.casefold):
            path = current_path / name
            if (
                path.suffix.lower() in SUPPORTED_VIDEO_EXTENSIONS
                and path.is_file()
                and not path.is_symlink()
            ):
                yield path.resolve()


def plan_video_jobs(
    input_paths: Iterable[Path],
    output_dir: Path | None = None,
    recursive: bool = False,
) -> list[VideoJob]:
    """Plan a batch; overlapping inputs are processed once and no paths are created.

    A stable source-path suffix prevents equal names in different input directories
    from sharing outputs, even across separate invocations or changed input lists.
    Without an explicit destination, each video's parent receives an output folder.
    """
    destination = output_dir.expanduser().resolve() if output_dir is not None else None
    if destination is not None and destination.exists() and not destination.is_dir():
        raise ValidationError(f"Output path is not a directory: {destination}")

    videos = set()
    for input_path in input_paths:
        path = input_path.expanduser().resolve()
        if path.is_dir():
            videos.update(_directory_videos(path, recursive, destination))
        elif path.is_file():
            if path.suffix.lower() not in SUPPORTED_VIDEO_EXTENSIONS:
                raise ValidationError(f"Unsupported video file extension: {path.suffix}")
            videos.add(path)
        else:
            raise ValidationError(f"Input path does not exist or is not a file/directory: {path}")

    jobs = []
    for video in sorted(videos, key=lambda path: (str(path).casefold(), str(path))):
        identity = os.path.normcase(str(video)).encode("utf-8")
        suffix = hashlib.sha256(identity).hexdigest()[:12]
        folder = f"{video.name}-{suffix}"
        root = destination if destination is not None else video.parent / DEFAULT_OUTPUT_FOLDER
        jobs.append(VideoJob(video, root / folder))
    return jobs
