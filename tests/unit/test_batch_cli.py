"""Directory workflow tests at the CLI/pipeline boundary, without model inference."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from click.testing import CliRunner
from rich.console import Console

from milktk import cli
from milktk.data.config import Config
from milktk.utils.exceptions import VideoFileError


def make_video(directory: Path, name: str = "clip.mp4") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    video = directory / name
    video.write_bytes(b"video fixture")
    return video.resolve()


@pytest.fixture
def cli_boundary(monkeypatch):
    """Keep real discovery/configuration but replace expensive processing."""
    metadata = {
        "duration": 1.0,
        "width": 640,
        "height": 480,
        "fps": 24.0,
        "codec": "h264",
    }
    validate = Mock(return_value={"metadata": metadata})
    requirements = Mock(return_value=[])
    pipeline = Mock(return_value=(SimpleNamespace(success=True, error_message=None), None))
    create_directories = Mock()
    monkeypatch.setattr(cli, "validate_video_file", validate)
    monkeypatch.setattr(cli, "validate_system_requirements", requirements)
    monkeypatch.setattr(cli, "create_and_run_pipeline", pipeline)
    monkeypatch.setattr(cli, "setup_logging_and_formatting", Mock(return_value=(False, Mock())))
    monkeypatch.setattr(cli, "show_processing_plan", Mock())
    monkeypatch.setattr(cli, "console", Console(width=240, force_terminal=False))
    monkeypatch.setattr(cli.signal, "signal", Mock())
    monkeypatch.setattr(Config, "create_directories", create_directories)
    return SimpleNamespace(
        runner=CliRunner(),
        pipeline=pipeline,
        validate=validate,
        requirements=requirements,
        create_directories=create_directories,
        metadata=metadata,
    )


def test_directory_defaults_to_people_and_faces_in_local_output(tmp_path, cli_boundary):
    video = make_video(tmp_path / "videos")

    result = cli_boundary.runner.invoke(cli.main, [str(video.parent)])

    assert result.exit_code == 0, result.output
    cli_boundary.pipeline.assert_called_once()
    source, destination, config = cli_boundary.pipeline.call_args.args[:3]
    assert source == video
    assert destination.parent == video.parent / "output"
    assert destination.name.startswith(video.name)
    assert config.output.image.enable_pose_cropping is True
    assert config.output.image.crop_ratio == "any"
    assert config.output.image.face_crop_enabled is True


def test_directory_preserves_explicit_config_and_allows_cli_crop_override(tmp_path, cli_boundary):
    video = make_video(tmp_path / "videos")
    config_path = tmp_path / "settings.json"
    config_path.write_text(
        '{"models":{"device":"gpu"},"logging":{"level":"DEBUG"},'
        '"output":{"image":{"enable_pose_cropping":false,"face_crop_enabled":false}}}'
    )
    arguments = [str(video.parent), "--config", str(config_path)]
    result = cli_boundary.runner.invoke(cli.main, arguments)
    assert result.exit_code == 0, result.output
    config = cli_boundary.pipeline.call_args.args[2]
    assert config.models.device == "gpu"
    assert config.logging.level.value == "DEBUG"
    assert config.output.image.enable_pose_cropping is False
    assert config.output.image.face_crop_enabled is False

    result = cli_boundary.runner.invoke(cli.main, arguments + ["--crop-ratio", "1:1"])
    assert result.exit_code == 0, result.output
    config = cli_boundary.pipeline.call_args.args[2]
    assert config.output.image.enable_pose_cropping is True
    assert config.output.image.crop_ratio == "1:1"


def test_completed_video_without_images_is_reported(tmp_path, cli_boundary):
    video = make_video(tmp_path / "videos")
    cli_boundary.pipeline.return_value = (
        SimpleNamespace(success=True, error_message=None, output_files=[]),
        None,
    )
    result = cli_boundary.runner.invoke(cli.main, [str(video.parent)])
    assert result.exit_code == 0, result.output
    assert "No images selected" in result.output
    assert "Completed without images: 1" in result.output


def test_explicit_output_is_shared_root_without_same_name_collisions(tmp_path, cli_boundary):
    first = make_video(tmp_path / "first", "same.mp4")
    second = make_video(tmp_path / "second", "same.mp4")
    third = make_video(tmp_path / "second", "same.mov")
    output = tmp_path / "dataset"

    result = cli_boundary.runner.invoke(
        cli.main, [str(first.parent), str(second.parent), "--output-dir", str(output)]
    )

    assert result.exit_code == 0, result.output
    calls = cli_boundary.pipeline.call_args_list
    assert {call.args[0] for call in calls} == {first, second, third}
    destinations = [call.args[1] for call in calls]
    assert len(set(destinations)) == 3
    assert all(destination.parent == output for destination in destinations)
    assert not (first.parent / "output").exists()
    assert not (second.parent / "output").exists()


def test_recursive_scan_and_overlapping_inputs_process_each_video_once(tmp_path, cli_boundary):
    root = tmp_path / "videos"
    first = make_video(root, "first.MP4")
    nested = make_video(root / "nested", "second.MkV")
    (root / "notes.txt").write_text("not a video")

    result = cli_boundary.runner.invoke(
        cli.main, [str(root), str(nested.parent), str(first), "--recursive"]
    )

    assert result.exit_code == 0, result.output
    calls = cli_boundary.pipeline.call_args_list
    assert len(calls) == 2
    assert {call.args[0] for call in calls} == {first, nested}
    for call in calls:
        assert call.args[1].parent == call.args[0].parent / "output"


def test_directory_scan_is_not_recursive_by_default(tmp_path, cli_boundary):
    root = tmp_path / "videos"
    first = make_video(root)
    make_video(root / "nested", "nested.mp4")

    result = cli_boundary.runner.invoke(cli.main, [str(root)])

    assert result.exit_code == 0, result.output
    cli_boundary.pipeline.assert_called_once()
    assert cli_boundary.pipeline.call_args.args[0] == first


def test_recursive_scan_skips_generated_and_explicit_output_trees(tmp_path, cli_boundary):
    root = tmp_path / "videos"
    first = make_video(root)
    make_video(root / "output" / "old", "old.mp4")
    make_video(root / "nested" / "output", "old_nested.mov")
    output = root / "dataset"
    make_video(output / "old", "copied_source.mp4")

    result = cli_boundary.runner.invoke(cli.main, [str(root), "-r", "-o", str(output)])

    assert result.exit_code == 0, result.output
    cli_boundary.pipeline.assert_called_once()
    assert cli_boundary.pipeline.call_args.args[0] == first


@pytest.mark.parametrize("quiet", [False, True])
def test_dry_run_shows_routes_without_creating_directories_or_loading_models(
    tmp_path, cli_boundary, quiet
):
    video = make_video(tmp_path / "videos")
    output = tmp_path / "new dataset"
    args = [str(video.parent), "--output-dir", str(output), "--dry-run"]
    if quiet:
        args.append("--quiet")

    result = cli_boundary.runner.invoke(cli.main, args)

    assert result.exit_code == 0, result.output
    assert str(video) in result.output
    assert str(output) in result.output
    assert not output.exists()
    cli_boundary.create_directories.assert_not_called()
    cli_boundary.requirements.assert_not_called()
    cli_boundary.validate.assert_not_called()
    cli_boundary.pipeline.assert_not_called()


def test_output_route_is_stable_when_other_inputs_are_added(tmp_path, cli_boundary):
    first = make_video(tmp_path / "first")
    second = make_video(tmp_path / "second")
    output = tmp_path / "dataset"
    first_result = cli_boundary.runner.invoke(cli.main, [str(first.parent), "-o", str(output)])
    assert first_result.exit_code == 0, first_result.output
    destination = cli_boundary.pipeline.call_args.args[1]
    cli_boundary.pipeline.reset_mock()

    second_result = cli_boundary.runner.invoke(
        cli.main, [str(second.parent), str(first.parent), "-o", str(output)]
    )

    assert second_result.exit_code == 0, second_result.output
    first_call = next(
        call for call in cli_boundary.pipeline.call_args_list if call.args[0] == first
    )
    assert first_call.args[1] == destination


def test_dry_run_keeps_long_routes_on_one_line(tmp_path, cli_boundary, monkeypatch):
    video = make_video(tmp_path / "a long source directory with spaces", "a long clip name.mp4")
    output = tmp_path / "a long destination directory with spaces"
    monkeypatch.setattr(cli, "console", Console(width=40, force_terminal=False))

    result = cli_boundary.runner.invoke(
        cli.main, [str(video.parent), "--output-dir", str(output), "--dry-run"]
    )

    assert result.exit_code == 0, result.output
    routes = [line for line in result.output.splitlines() if " -> " in line]
    assert len(routes) == 1
    source, destination = routes[0].split(" -> ")
    assert source == str(video)
    assert Path(destination).parent == output
    assert Path(destination).name.startswith(video.name + "-")
    assert not output.exists()


def test_single_file_keeps_existing_output_and_crop_defaults(tmp_path, cli_boundary):
    video = make_video(tmp_path)

    result = cli_boundary.runner.invoke(cli.main, [str(video)])

    assert result.exit_code == 0, result.output
    source, destination, config = cli_boundary.pipeline.call_args.args[:3]
    assert source == video
    assert destination == video.parent
    assert config.output.image.enable_pose_cropping is False
    assert config.output.image.crop_ratio is None


def test_batch_honors_explicit_crop_face_and_processing_options(tmp_path, cli_boundary):
    video = make_video(tmp_path / "videos")

    result = cli_boundary.runner.invoke(
        cli.main,
        [
            str(video.parent),
            "--crop-ratio",
            "1:1",
            "--no-output-face-crop-enabled",
            "--max-frames",
            "20",
            "--resize",
            "512",
            "--force",
            "--keep-temp",
        ],
    )

    assert result.exit_code == 0, result.output
    config = cli_boundary.pipeline.call_args.args[2]
    assert config.output.image.crop_ratio == "1:1"
    assert config.output.image.face_crop_enabled is False
    assert config.output.image.resize == 512
    assert config.frame_extraction.max_frames_per_video == 20
    assert config.processing.force_restart is True
    assert config.storage.keep_temp is True


@pytest.mark.parametrize("failure_kind", ["validation", "metadata", "pipeline_result", "exception"])
def test_bad_video_does_not_stop_later_videos(tmp_path, cli_boundary, failure_kind):
    bad = make_video(tmp_path, "a_bad.mp4")
    good = make_video(tmp_path, "b_good.mp4")
    success = (SimpleNamespace(success=True, error_message=None), None)
    if failure_kind == "validation":
        cli_boundary.validate.side_effect = [
            VideoFileError("corrupt video"),
            {"metadata": cli_boundary.metadata},
        ]
    elif failure_kind == "metadata":
        cli_boundary.validate.side_effect = [
            {"metadata": {"error": "corrupt video"}},
            {"metadata": cli_boundary.metadata},
        ]
    elif failure_kind == "pipeline_result":
        cli_boundary.pipeline.side_effect = [
            (SimpleNamespace(success=False, error_message="corrupt video"), None),
            success,
        ]
    else:
        cli_boundary.pipeline.side_effect = [RuntimeError("corrupt video"), success]

    result = cli_boundary.runner.invoke(cli.main, [str(tmp_path)])

    assert result.exit_code == 1, result.output
    assert cli_boundary.validate.call_count == 2
    assert cli_boundary.pipeline.call_args_list[-1].args[0] == good
    assert bad.name in result.output
    assert "corrupt video" in result.output
    assert "failed" in result.output.lower()
    cli_boundary.requirements.assert_called_once()


@pytest.mark.parametrize("interrupt_kind", ["keyboard", "pipeline_result"])
def test_interruption_stops_batch(tmp_path, cli_boundary, interrupt_kind):
    make_video(tmp_path, "a_first.mp4")
    make_video(tmp_path, "b_second.mp4")
    if interrupt_kind == "keyboard":
        cli_boundary.pipeline.side_effect = KeyboardInterrupt
    else:
        cli_boundary.pipeline.return_value = (
            SimpleNamespace(success=False, error_message="Processing interrupted by user"),
            None,
        )

    result = cli_boundary.runner.invoke(cli.main, [str(tmp_path)])

    assert result.exit_code != 0, result.output
    cli_boundary.pipeline.assert_called_once()
    assert "interrupt" in result.output.lower()


def test_missing_dependencies_stop_before_any_video(tmp_path, cli_boundary):
    make_video(tmp_path, "a_first.mp4")
    make_video(tmp_path, "b_second.mp4")
    cli_boundary.requirements.return_value = ["Missing required dependency: ffmpeg"]

    result = cli_boundary.runner.invoke(cli.main, [str(tmp_path)])

    assert result.exit_code != 0, result.output
    cli_boundary.requirements.assert_called_once()
    cli_boundary.pipeline.assert_not_called()
    assert "ffmpeg" in result.output.lower()


def test_empty_directory_reports_no_videos(tmp_path, cli_boundary):
    (tmp_path / "notes.txt").write_text("no videos")

    result = cli_boundary.runner.invoke(cli.main, [str(tmp_path)])

    assert result.exit_code == 1, result.output
    assert "no" in result.output.lower() and "video" in result.output.lower()
    cli_boundary.pipeline.assert_not_called()


def test_explicit_unsupported_file_is_rejected(tmp_path, cli_boundary):
    unsupported = tmp_path / "notes.txt"
    unsupported.write_text("not a video")

    result = cli_boundary.runner.invoke(cli.main, [str(unsupported), "--dry-run"])

    assert result.exit_code != 0, result.output
    assert "unsupported" in result.output.lower()
    cli_boundary.pipeline.assert_not_called()


def test_help_and_version_do_not_require_inputs(cli_boundary):
    for option in ("--help", "--version"):
        result = cli_boundary.runner.invoke(cli.main, [option])
        assert result.exit_code == 0, result.output
    cli_boundary.requirements.assert_not_called()
    cli_boundary.pipeline.assert_not_called()
