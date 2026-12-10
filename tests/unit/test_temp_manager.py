"""Unit tests for TempManager."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from personfromvid.core import TempManager
from personfromvid.data.config import Config, StorageConfig
from personfromvid.utils.exceptions import TempDirectoryError


class TestTempManager:
    """Test TempManager functionality."""

    @pytest.fixture
    def temp_video_file(self):
        """Create a temporary video file for testing."""
        with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as f:
            # Write some dummy content
            f.write(b"dummy video content for testing")
            temp_path = Path(f.name)

        yield temp_path

        # Cleanup
        if temp_path.exists():
            temp_path.unlink()

    @pytest.fixture
    def temp_cache_dir(self):
        """Create a temporary cache directory for testing."""
        temp_dir = Path(tempfile.mkdtemp())
        yield temp_dir

        # Cleanup
        import shutil
        if temp_dir.exists():
            shutil.rmtree(temp_dir)

    @pytest.fixture
    def mock_config(self, temp_cache_dir):
        """Create a mock config with temporary cache directory."""
        storage_config = StorageConfig(cache_directory=temp_cache_dir)
        config = Config(storage=storage_config)
        return config

    @pytest.fixture
    def temp_manager(self, temp_video_file, mock_config):
        """Create a TempManager instance for testing."""
        manager = TempManager(str(temp_video_file), mock_config)
        yield manager

        # Cleanup temp directory if it exists
        if manager.temp_dir_path.exists():
            manager.cleanup_temp_files()

    def test_temp_manager_initialization(self, temp_video_file, mock_config):
        """Test TempManager initialization."""
        manager = TempManager(str(temp_video_file), mock_config)

        assert manager.video_path == temp_video_file
        assert manager.temp_dir_name.startswith(f"temp_{temp_video_file.stem}_")
        assert len(manager.temp_dir_name.rsplit("_", 1)[1]) == 16

        # Check that temp directory is in cache directory
        expected_temp_path = mock_config.storage.cache_directory / "temp" / manager.temp_dir_name
        assert manager.temp_dir_path == expected_temp_path

        # Initially no subdirectories should be set
        assert manager.frames_dir is None

    @pytest.mark.parametrize("second_name", ["other/clip.mp4", "clip.mkv"])
    def test_same_stem_videos_have_isolated_workspaces(self, tmp_path, mock_config, second_name):
        """Retained frames and state for one source cannot be reused or deleted by another."""
        first_video = tmp_path / "clip.mp4"
        second_video = tmp_path / second_name
        second_video.parent.mkdir(parents=True, exist_ok=True)
        first_video.write_bytes(b"first video")
        second_video.write_bytes(b"second video")
        first = TempManager(str(first_video), mock_config)
        second = TempManager(str(second_video), mock_config)

        first.create_temp_structure()
        second.create_temp_structure()
        first.get_temp_file_path("clip_info.json").write_text("first state")
        second_state = second.get_temp_file_path("clip_info.json")
        second_state.write_text("second state")
        second_frame = second.get_frames_dir() / "frame.jpg"
        second_frame.write_bytes(b"second frame")

        assert first.temp_dir_path != second.temp_dir_path
        first.cleanup_temp_files()
        assert second_state.read_text() == "second state"
        assert second_frame.read_bytes() == b"second frame"

    @pytest.mark.parametrize("include_destination", [False, True])
    def test_relative_and_absolute_source_paths_share_workspace(
        self, tmp_path, mock_config, monkeypatch, include_destination
    ):
        """A rerun from a different working directory still finds the same state."""
        video = tmp_path / "clip.mp4"
        video.write_bytes(b"video")
        absolute_manager = TempManager(
            str(video),
            mock_config,
            output_directory=tmp_path / "output" if include_destination else None,
        )
        monkeypatch.chdir(tmp_path)
        relative_manager = TempManager(
            "clip.mp4",
            mock_config,
            output_directory=Path("output") if include_destination else None,
        )

        assert absolute_manager.temp_dir_path == relative_manager.temp_dir_path

    @pytest.mark.skipif(os.name != "nt", reason="Windows paths are case insensitive")
    @pytest.mark.parametrize("include_destination", [False, True])
    def test_windows_source_path_case_shares_workspace(
        self, tmp_path, mock_config, include_destination
    ):
        """Path spelling must not split resumable workspaces on Windows."""
        video = tmp_path / "Clip.mp4"
        video.write_bytes(b"video")
        output = tmp_path / "Output"
        first = TempManager(
            str(video), mock_config, output_directory=output if include_destination else None
        )
        second = TempManager(
            str(video).swapcase(),
            mock_config,
            output_directory=Path(str(output).swapcase()) if include_destination else None,
        )

        assert first.temp_dir_path == second.temp_dir_path

    def test_custom_temp_directory_keeps_source_isolation(self, tmp_path, mock_config):
        """A configured temporary root still provides one workspace per source."""
        mock_config.storage.temp_directory = tmp_path / "work"
        first = TempManager(str(tmp_path / "first" / "clip.mp4"), mock_config)
        second = TempManager(str(tmp_path / "second" / "clip.mp4"), mock_config)

        assert first.temp_dir_path.parent == mock_config.storage.temp_directory
        assert second.temp_dir_path.parent == mock_config.storage.temp_directory
        assert first.temp_dir_path != second.temp_dir_path

    def test_create_temp_structure(self, temp_manager):
        """Test creating temporary directory structure."""
        # Create structure
        temp_path = temp_manager.create_temp_structure()

        # Verify main directory was created
        assert temp_path.exists()
        assert temp_path.is_dir()
        assert temp_path == temp_manager.temp_dir_path

        # Verify subdirectories were created
        assert temp_manager.frames_dir.exists()

        # Verify subdirectories are correct paths
        assert temp_manager.frames_dir == temp_path / "frames"

    def test_cleanup_temp_files(self, temp_manager):
        """Test cleaning up temporary files."""
        # Create temp structure
        temp_manager.create_temp_structure()

        # Create some test files
        test_file = temp_manager.frames_dir / "test_frame.jpg"
        test_file.write_text("test content")

        # Verify file exists
        assert test_file.exists()
        assert temp_manager.temp_dir_path.exists()

        # Cleanup
        temp_manager.cleanup_temp_files()

        # Verify everything is gone
        assert not temp_manager.temp_dir_path.exists()
        assert not test_file.exists()

    def test_cleanup_nonexistent_directory(self, temp_manager):
        """Test cleanup when directory doesn't exist."""
        # Should not raise error
        temp_manager.cleanup_temp_files()
        assert not temp_manager.temp_dir_path.exists()

    def test_get_temp_path(self, temp_manager):
        """Test getting temp directory path."""
        # Should raise error before creation
        with pytest.raises(TempDirectoryError, match="Temp directory has not been created"):
            temp_manager.get_temp_path()

        # Should work after creation
        temp_manager.create_temp_structure()
        path = temp_manager.get_temp_path()
        assert path == temp_manager.temp_dir_path
        assert path.exists()

    def test_get_subdirectory_paths(self, temp_manager):
        """Test getting subdirectory paths."""
        # Should raise errors before creation
        with pytest.raises(TempDirectoryError, match="Frames directory has not been created"):
            temp_manager.get_frames_dir()

        # Should work after creation
        temp_manager.create_temp_structure()

        frames_dir = temp_manager.get_frames_dir()

        assert frames_dir.exists()

    def test_get_temp_file_path(self, temp_manager):
        """Test getting temporary file paths."""
        temp_manager.create_temp_structure()

        # Test without subdirectory
        file_path = temp_manager.get_temp_file_path("test.txt")
        assert file_path == temp_manager.temp_dir_path / "test.txt"

        # Test with subdirectories
        frame_path = temp_manager.get_temp_file_path("frame001.jpg", "frames")
        assert frame_path == temp_manager.frames_dir / "frame001.jpg"

        # Test invalid subdirectory
        with pytest.raises(ValueError, match="Unknown subdirectory"):
            temp_manager.get_temp_file_path("test.txt", "invalid")

    def test_monitor_disk_space(self, temp_manager):
        """Test disk space monitoring - now simplified."""
        temp_manager.create_temp_structure()

        # Always returns True now (disk checking removed)
        result = temp_manager.monitor_disk_space(1.0)
        assert result is True

    def test_get_temp_usage_info(self, temp_manager):
        """Test getting temporary directory usage information."""
        # Before creation
        info = temp_manager.get_temp_usage_info()
        assert info["exists"] is False
        assert info["size_mb"] == 0.0
        assert info["file_count"] == 0

        # After creation
        temp_manager.create_temp_structure()

        # Create some test files
        (temp_manager.frames_dir / "frame1.jpg").write_text("frame content")

        info = temp_manager.get_temp_usage_info()
        assert info["exists"] is True
        assert info["size_mb"] > 0
        assert info["file_count"] == 1

        # Check subdirectory info
        assert "frames" in info["subdirs"]
        assert info["subdirs"]["frames"]["file_count"] == 1

    def test_context_manager(self, temp_video_file, mock_config):
        """Test TempManager as context manager."""
        temp_dir_path = None

        # Use as context manager
        with TempManager(str(temp_video_file), mock_config) as manager:
            temp_dir_path = manager.temp_dir_path
            assert temp_dir_path.exists()
            assert manager.frames_dir.exists()

        # Should be cleaned up after exiting
        assert not temp_dir_path.exists()

    def test_context_manager_with_exception(self, temp_video_file, mock_config):
        """Test TempManager context manager with exception."""
        temp_dir_path = None

        try:
            with TempManager(str(temp_video_file), mock_config) as manager:
                temp_dir_path = manager.temp_dir_path
                assert temp_dir_path.exists()
                raise ValueError("Test exception")
        except ValueError:
            pass  # Expected exception

        # Should still be cleaned up after exception
        assert not temp_dir_path.exists()

    def test_force_cleanup(self, temp_manager):
        """Test force cleanup functionality."""
        temp_manager.create_temp_structure()

        # Create a test file
        test_file = temp_manager.frames_dir / "test.txt"
        test_file.write_text("test content")

        # Mock the initial rmtree to fail
        with patch('shutil.rmtree') as mock_rmtree:
            mock_rmtree.side_effect = [None, None]  # First call succeeds, second call (if any) succeeds
            temp_manager.cleanup_temp_files()

    def test_get_directory_size(self, temp_manager):
        """Test getting directory size."""
        temp_manager.create_temp_structure()

        # Create files with known sizes
        (temp_manager.frames_dir / "file1.txt").write_text("a" * 100)
        (temp_manager.frames_dir / "file2.txt").write_text("b" * 200)

        size = temp_manager._get_directory_size(temp_manager.frames_dir)
        assert size == 300

    def test_count_files(self, temp_manager):
        """Test counting files in directory."""
        temp_manager.create_temp_structure()

        # Create some files
        (temp_manager.frames_dir / "file1.txt").write_text("content1")
        (temp_manager.frames_dir / "file2.txt").write_text("content2")

        frames_count = temp_manager._count_files(temp_manager.frames_dir)

        assert frames_count == 2

    def test_create_temp_structure_permission_error(self, temp_video_file, mock_config):
        """Test handling permission errors during temp structure creation."""
        manager = TempManager(str(temp_video_file), mock_config)

        with patch.object(Path, 'mkdir', side_effect=PermissionError("Permission denied")):
            with pytest.raises(TempDirectoryError, match="Cannot create temp directory"):
                manager.create_temp_structure()

    def test_cleanup_with_locked_files(self, temp_manager):
        """Test cleanup when some files are locked."""
        temp_manager.create_temp_structure()

        # Create a test file
        test_file = temp_manager.frames_dir / "locked_file.txt"
        test_file.write_text("locked content")

        # Mock shutil.rmtree to simulate locked files
        with patch('shutil.rmtree') as mock_rmtree:
            mock_rmtree.side_effect = OSError("File is locked")

            # Should not raise exception (cleanup is best effort)
            temp_manager.cleanup_temp_files()

            # Verify rmtree was called
            mock_rmtree.assert_called()
