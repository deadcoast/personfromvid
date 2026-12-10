"""Regressions for resumable batches and truthful output failure reporting."""

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest

from personfromvid.core.pipeline import ProcessingPipeline
from personfromvid.core.steps.output_generation import OutputGenerationStep
from personfromvid.data.config import Config
from personfromvid.data.constants import get_pipeline_step_names
from personfromvid.data.pipeline_state import PipelineState, VideoMetadata
from personfromvid.utils.exceptions import ImageWriteError, InterruptionError


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    """Use the real orchestrator and state with no decoding or AI models."""
    video = tmp_path / "source.mp4"
    video.write_bytes(b"video fixture")
    output = tmp_path / "output"
    output.mkdir()
    config = Config()
    config.logging.enable_structured_output = False
    context = SimpleNamespace(
        video_path=video,
        video_base_name=video.stem,
        output_directory=output,
        config=config,
        temp_manager=Mock(),
    )
    instance = ProcessingPipeline(context)
    instance.state = PipelineState(
        video_file=str(video),
        video_hash="fixture",
        video_metadata=VideoMetadata(1.0, 24.0, 640, 480, "h264", 24, 13, "mp4"),
        model_versions={},
        created_at=datetime.now(),
        last_updated=datetime.now(),
    )
    instance.state_manager = Mock()
    monkeypatch.setattr(instance, "_initialize_state_management", Mock())
    monkeypatch.setattr(instance, "_initialize_steps", Mock())
    monkeypatch.setattr(instance, "_setup_interruption_handling", Mock())
    monkeypatch.setattr(instance, "_restore_signal_handlers", Mock())
    return instance


@pytest.mark.parametrize(
    ("selection_step", "resume_step", "expected"),
    [
        ("person_selection", "person_selection", ["person_selection", "output_generation"]),
        ("person_selection", "output_generation", ["output_generation"]),
        ("frame_selection", "output_generation", ["output_generation"]),
        ("person_selection", "frame_selection", ["person_selection", "output_generation"]),
    ],
)
def test_resume_does_not_skip_steps_after_inactive_selection(
    pipeline, selection_step, resume_step, expected
):
    executed = []
    inactive = "frame_selection" if selection_step == "person_selection" else "person_selection"
    pipeline._steps = [
        SimpleNamespace(step_name=name, execute=lambda name=name: executed.append(name))
        for name in get_pipeline_step_names()
        if name != inactive
    ]

    result = pipeline._execute_pipeline_steps(start_from=resume_step)

    assert result.success is True
    assert executed == expected


@pytest.mark.parametrize("structured", [False, True])
def test_person_write_failure_marks_video_failed_and_preserves_partial_artifacts(
    pipeline, monkeypatch, structured
):
    if structured:
        pipeline.formatter = MagicMock()
    step = OutputGenerationStep(pipeline)
    pipeline._steps = [step]
    selections = [SimpleNamespace(person_id="first"), SimpleNamespace(person_id="second")]
    monkeypatch.setattr(step, "_detect_input_type", lambda: (selections, "person_selection"))
    writer = Mock()
    partial_file = pipeline.context.output_directory / "first_face.jpg"

    def save_person(selection):
        if selection.person_id == "first":
            partial_file.write_bytes(b"saved image")
            return [str(partial_file)]
        raise ImageWriteError("disk full")

    writer.save_person_outputs.side_effect = save_person
    monkeypatch.setattr(
        "personfromvid.core.steps.output_generation.ImageWriter", Mock(return_value=writer)
    )

    result = pipeline.process()

    assert result.success is False
    assert "disk full" in result.error_message
    assert pipeline.state.is_step_failed("output_generation")
    assert not pipeline.state.is_step_completed("output_generation")
    assert partial_file.read_bytes() == b"saved image"
    pipeline.temp_manager.cleanup_temp_files.assert_not_called()
    pipeline.state_manager.save_state.assert_called()


@pytest.mark.parametrize("structured", [False, True])
def test_person_output_interruption_is_not_swallowed(pipeline, monkeypatch, structured):
    if structured:
        pipeline.formatter = MagicMock()
    step = OutputGenerationStep(pipeline)
    pipeline._steps = [step]
    selections = [SimpleNamespace(person_id="first")]
    monkeypatch.setattr(step, "_detect_input_type", lambda: (selections, "person_selection"))
    writer = Mock()
    writer.save_person_outputs.side_effect = InterruptionError("Processing interrupted")
    monkeypatch.setattr(
        "personfromvid.core.steps.output_generation.ImageWriter", Mock(return_value=writer)
    )

    result = pipeline.process()

    assert result.success is False
    assert result.error_message == "Processing interrupted by user"
    assert not pipeline.state.is_step_completed("output_generation")
    pipeline.temp_manager.cleanup_temp_files.assert_not_called()


def test_no_selected_people_is_still_a_successful_empty_result(pipeline, monkeypatch):
    step = OutputGenerationStep(pipeline)
    pipeline._steps = [step]
    monkeypatch.setattr(step, "_detect_input_type", lambda: ([], "none"))

    result = pipeline.process()

    assert result.success is True
    assert result.output_files == []
    assert pipeline.state.is_step_completed("output_generation")
