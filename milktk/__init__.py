"""milktk - AI-powered video frame extraction and pose categorization.

This package provides tools for analyzing video files to extract and categorize
high-quality frames containing people in specific poses and head orientations.
"""

from importlib import metadata
from pathlib import Path

# Public API exports - moved here to fix E402
from .data.config import Config, get_default_config, load_config
from .utils.exceptions import MilktkError
from .utils.logging import get_logger, setup_logging


def _get_version() -> str:
    """Use installed metadata, falling back to an uninstalled source checkout."""
    try:
        return metadata.version("milktk")
    except metadata.PackageNotFoundError:
        pass

    try:
        try:
            import tomllib
        except ImportError:
            import tomli as tomllib

        pyproject_path = Path(__file__).parent.parent / "pyproject.toml"
        with pyproject_path.open("rb") as f:
            project = tomllib.load(f).get("project", {})
        if isinstance(project, dict) and project.get("name") == "milktk":
            source_version = project.get("version")
            if isinstance(source_version, str) and source_version.strip():
                return source_version
    except (ImportError, OSError, ValueError):
        pass

    return "0+unknown"


__version__ = _get_version()
__author__ = "milktk Project"
__description__ = "Extract and categorize high-quality frames containing people in specific poses from video files"

# Public API exports removed from here - moved to top of file

__all__ = [
    "Config",
    "get_default_config",
    "load_config",
    "MilktkError",
    "setup_logging",
    "get_logger",
    "__version__",
    "__author__",
    "__description__",
]
