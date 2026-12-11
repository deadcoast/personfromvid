"""Custom exception classes for milktk.

This module defines the exception hierarchy for the video processing pipeline,
providing structured error handling and informative error messages.
"""

from typing import Any, Dict, Optional


class MilktkError(Exception):
    """Base exception class for milktk errors."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        self.message = message
        self.details = details or {}
        super().__init__(self.message)

    def __str__(self) -> str:
        if self.details:
            details_str = ", ".join(f"{k}={v}" for k, v in self.details.items())
            return f"{self.message} ({details_str})"
        return self.message


class ConfigurationError(MilktkError):
    """Raised when there are configuration-related errors."""

    pass


class ValidationError(MilktkError):
    """Raised when input validation fails."""

    pass


class VideoProcessingError(MilktkError):
    """Base class for video processing errors."""

    pass


class VideoFileError(VideoProcessingError):
    """Raised when there are issues with video file access or format."""

    pass


class FrameExtractionError(VideoProcessingError):
    """Raised when frame extraction fails."""

    pass


class ModelError(MilktkError):
    """Base class for AI model-related errors."""

    pass


class ModelNotFoundError(ModelError):
    """Raised when a required model is not found."""

    pass


class ModelDownloadError(ModelError):
    """Raised when model download fails."""

    pass


class ModelIntegrityError(ModelError):
    """Raised when model integrity verification fails."""

    pass


class ModelLoadingError(ModelError):
    """Raised when model loading fails."""

    pass


class ModelInferenceError(ModelError):
    """Raised when model inference fails."""

    pass


class FaceDetectionError(ModelInferenceError):
    """Raised when face detection fails."""

    pass


class PoseEstimationError(ModelInferenceError):
    """Raised when pose estimation fails."""

    pass


class HeadPoseEstimationError(ModelInferenceError):
    """Raised when head pose estimation fails."""

    pass


class FaceRestorationError(ModelInferenceError):
    """Raised when face restoration fails."""

    pass


class AnalysisError(MilktkError):
    """Base class for analysis-related errors."""

    pass


class QualityAssessmentError(AnalysisError):
    """Raised when quality assessment fails."""

    pass


class PoseClassificationError(AnalysisError):
    """Raised when pose classification fails."""

    pass


class HeadAngleClassificationError(AnalysisError):
    """Raised when head angle classification fails."""

    pass


class CloseupDetectionError(AnalysisError):
    """Raised when closeup detection fails."""

    pass


class OutputError(MilktkError):
    """Base class for output generation errors."""

    pass


class ImageWriteError(OutputError):
    """Raised when image writing fails."""

    pass


class MetadataWriteError(OutputError):
    """Raised when metadata writing fails."""

    pass


class StateManagementError(MilktkError):
    """Base class for state management errors."""

    pass


class StateLoadError(StateManagementError):
    """Raised when loading pipeline state fails."""

    pass


class StateSaveError(StateManagementError):
    """Raised when saving pipeline state fails."""

    pass


class TempDirectoryError(MilktkError):
    """Raised when temporary directory operations fail."""

    pass


class DiskSpaceError(MilktkError):
    """Raised when there is insufficient disk space."""

    pass


class InterruptionError(MilktkError):
    """Raised when processing is interrupted by user."""

    pass


class PipelineInterruptedError(InterruptionError):
    """Raised when pipeline processing is interrupted."""

    pass


class TimeoutError(MilktkError):
    """Raised when processing exceeds time limits."""

    pass


class DependencyError(MilktkError):
    """Raised when required dependencies are missing or incompatible."""

    pass


class GPUError(MilktkError):
    """Raised when GPU-related operations fail."""

    pass


# Error code mapping for structured error handling
ERROR_CODES = {
    MilktkError: "MILKTK_000",
    ConfigurationError: "MILKTK_001",
    ValidationError: "MILKTK_002",
    VideoProcessingError: "MILKTK_100",
    VideoFileError: "MILKTK_101",
    FrameExtractionError: "MILKTK_102",
    ModelError: "MILKTK_200",
    ModelNotFoundError: "MILKTK_200A",
    ModelDownloadError: "MILKTK_201",
    ModelIntegrityError: "MILKTK_201A",
    ModelLoadingError: "MILKTK_202",
    ModelInferenceError: "MILKTK_203",
    FaceDetectionError: "MILKTK_204",
    PoseEstimationError: "MILKTK_205",
    HeadPoseEstimationError: "MILKTK_206",
    FaceRestorationError: "MILKTK_207",
    AnalysisError: "MILKTK_300",
    QualityAssessmentError: "MILKTK_301",
    PoseClassificationError: "MILKTK_302",
    HeadAngleClassificationError: "MILKTK_303",
    CloseupDetectionError: "MILKTK_304",
    OutputError: "MILKTK_400",
    ImageWriteError: "MILKTK_401",
    MetadataWriteError: "MILKTK_402",
    StateManagementError: "MILKTK_500",
    StateLoadError: "MILKTK_501",
    StateSaveError: "MILKTK_502",
    TempDirectoryError: "MILKTK_503",
    DiskSpaceError: "MILKTK_504",
    InterruptionError: "MILKTK_505",
    PipelineInterruptedError: "MILKTK_505A",
    TimeoutError: "MILKTK_506",
    DependencyError: "MILKTK_507",
    GPUError: "MILKTK_508",
}


def get_error_code(exception_class: type) -> str:
    """Get error code for exception class."""
    return ERROR_CODES.get(exception_class, "MILKTK_000")


def format_exception_message(
    exception: Exception, include_traceback: bool = False
) -> str:
    """Format exception message with optional traceback."""
    if isinstance(exception, MilktkError):
        error_code = get_error_code(type(exception))
        message = f"[{error_code}] {exception.message}"

        if exception.details:
            details = ", ".join(f"{k}={v}" for k, v in exception.details.items())
            message += f" (Details: {details})"
    else:
        message = f"[SYSTEM] {str(exception)}"

    if include_traceback:
        import traceback

        tb = traceback.format_exception(
            type(exception), exception, exception.__traceback__
        )
        message += "\n" + "".join(tb)

    return message
