"""Unit tests for ProcessingContext."""

import hashlib
import tempfile
from dataclasses import FrozenInstanceError
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from personfromvid.core.state_manager import StateManager
from personfromvid.data import Config, PipelineState, ProcessingContext, VideoMetadata
from personfromvid.data.constants import get_pipeline_step_names


class TestProcessingContext:
    """Test ProcessingContext functionality."""

    @pytest.fixture
    def temp_video_file(self):
        """Create a temporary video file for testing."""
        with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as f:
            f.write(b'dummy video content for testing')
            temp_path = Path(f.name)

        yield temp_path

        # Cleanup
        if temp_path.exists():
            temp_path.unlink()

    @pytest.fixture
    def config(self):
        """Create a Config instance for testing."""
        return Config()

    @pytest.fixture
    def processing_context(self, temp_video_file, config):
        """Create a ProcessingContext instance for testing."""
        output_dir = temp_video_file.parent / 'test_output'

        with patch('personfromvid.core.temp_manager.TempManager') as MockTempManager:
            mock_instance = MockTempManager.return_value
            mock_instance.get_temp_path.return_value = Path('/tmp/fake_temp')
            mock_instance.get_frames_dir.return_value = Path('/tmp/fake_temp/frames')

            context = ProcessingContext(
                video_path=temp_video_file,
                video_base_name=temp_video_file.stem,
                config=config,
                output_directory=output_dir
            )

            yield context, MockTempManager

        # Cleanup output directory
        if output_dir.exists():
            # Be careful with rmtree in tests
            import shutil
            shutil.rmtree(output_dir, ignore_errors=True)

    def test_processing_context_creation(self, processing_context, temp_video_file):
        """Test ProcessingContext creation with valid parameters."""
        context, MockTempManager = processing_context
        assert context.video_path == temp_video_file
        assert context.video_base_name == temp_video_file.stem
        assert isinstance(context.config, Config)
        assert context.output_directory.exists()

        # Verify TempManager was instantiated and used
        MockTempManager.assert_called_once_with(
            str(temp_video_file), context.config, output_directory=context.output_directory
        )
        context.temp_manager.create_temp_structure.assert_called_once()

    def test_changed_output_directory_cannot_reuse_completed_state(self, tmp_path, config):
        """A retained successful run must not make a different destination appear complete."""
        video = tmp_path / "clip.mp4"
        video.write_bytes(b"video content")
        config.storage.cache_directory = tmp_path / "cache"
        config.storage.keep_temp = True
        first = ProcessingContext(video, video.stem, config, tmp_path / "first_output")
        output_file = first.output_directory / "face.jpg"
        output_file.write_bytes(b"existing output")
        metadata = VideoMetadata(
            duration=1.0,
            fps=30.0,
            width=640,
            height=480,
            codec="h264",
            total_frames=30,
            file_size_bytes=video.stat().st_size,
            format="mp4",
        )
        now = datetime.now()
        completed_state = PipelineState(
            video_file=str(video),
            video_hash=hashlib.sha256(video.read_bytes()).hexdigest(),
            video_metadata=metadata,
            model_versions={},
            created_at=now,
            last_updated=now,
            processing_stats={"output_files": [str(output_file)]},
        )
        for step_name in get_pipeline_step_names():
            completed_state.complete_step(step_name)
        StateManager(first).save_state(completed_state)

        second = ProcessingContext(video, video.stem, config, tmp_path / "second_output")
        assert second.temp_directory != first.temp_directory
        assert StateManager(second).load_state() is None
        assert output_file.read_bytes() == b"existing output"

        # Rerunning the original destination must still find its retained state.
        original_destination = ProcessingContext(video, video.stem, config, first.output_directory)
        loaded = StateManager(original_destination).load_state()
        assert loaded.is_fully_completed()
        assert loaded.processing_stats["output_files"] == [str(output_file)]

    def test_processing_context_is_frozen(self, processing_context):
        """Test that ProcessingContext is immutable (frozen)."""
        context, _ = processing_context
        with pytest.raises(FrozenInstanceError):
            context.video_path = Path("different/path")

        with pytest.raises(FrozenInstanceError):
            context.config = Config()

    def test_video_properties(self, processing_context, temp_video_file):
        """Test video-related properties."""
        context, _ = processing_context
        assert context.video_name == temp_video_file.name
        assert context.video_stem == temp_video_file.stem
        assert context.video_suffix == temp_video_file.suffix
        assert context.video_suffix == '.mp4'

    def test_directory_properties(self, processing_context):
        """Test directory-related properties."""
        context, _ = processing_context
        assert context.temp_directory == Path('/tmp/fake_temp')
        assert context.frames_directory == Path('/tmp/fake_temp/frames')

    def test_output_directory_creation(self, temp_video_file, config):
        """Test that output directory is created during initialization."""
        output_dir = temp_video_file.parent / 'auto_created_output'

        # Ensure directory doesn't exist initially
        if output_dir.exists():
            import shutil
            shutil.rmtree(output_dir, ignore_errors=True)
        assert not output_dir.exists()

        # Create context - should create output directory
        with patch('personfromvid.core.temp_manager.TempManager'):
            ProcessingContext(
                video_path=temp_video_file,
                video_base_name=temp_video_file.stem,
                config=config,
                output_directory=output_dir
            )

        # Verify directory was created
        assert output_dir.exists()

        # Cleanup
        import shutil
        shutil.rmtree(output_dir, ignore_errors=True)

    def test_invalid_video_path(self, config):
        """Test ProcessingContext creation with invalid video path."""
        invalid_path = Path('nonexistent_video.mp4')
        output_dir = Path('output')

        with pytest.raises(FileNotFoundError):
            with patch('personfromvid.core.temp_manager.TempManager'):
                ProcessingContext(
                    video_path=invalid_path,
                    video_base_name='test',
                    config=config,
                    output_directory=output_dir
                )

    def test_directory_as_video_path(self, config):
        """Test ProcessingContext creation with directory instead of file."""
        # Create a temporary directory
        with tempfile.TemporaryDirectory() as temp_dir:
            dir_path = Path(temp_dir)
            output_dir = Path('output')

            with pytest.raises(ValueError, match="Video path is not a file"):
                with patch('personfromvid.core.temp_manager.TempManager'):
                    ProcessingContext(
                        video_path=dir_path,
                        video_base_name='test',
                        config=config,
                        output_directory=output_dir
                    )

    def test_context_attributes_consistency(self, processing_context):
        """Test that context attributes are consistent."""
        context, _ = processing_context
        # video_base_name should match the stem of video_path
        assert context.video_base_name == context.video_path.stem

        # video_stem property should match video_base_name
        assert context.video_stem == context.video_base_name

    def test_string_representation(self, processing_context):
        """Test that ProcessingContext has a reasonable string representation."""
        context, _ = processing_context
        # Should not raise an exception
        str_repr = str(context)
        assert 'ProcessingContext' in str_repr

        # Should include the video path info
        assert context.video_name in str_repr or context.video_path.name in str_repr
