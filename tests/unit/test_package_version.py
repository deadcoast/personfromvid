"""Version reporting must work for wheels as well as source checkouts."""

from unittest.mock import Mock

import pytest

import milktk


@pytest.fixture
def source_project(tmp_path, monkeypatch):
    """Place the fallback lookup beside a synthetic package, not this checkout."""
    monkeypatch.setattr(milktk, "__file__", str(tmp_path / "milktk" / "__init__.py"))
    return tmp_path / "pyproject.toml"


@pytest.mark.parametrize("project_name", ["milktk", "unrelated-project"])
def test_installed_metadata_takes_precedence_over_adjacent_pyproject(
    source_project, monkeypatch, project_name
):
    source_project.write_text(
        f'[project]\nname = "{project_name}"\nversion = "99.0.0"\n', encoding="utf-8"
    )
    installed_version = Mock(return_value="1.4.1")
    monkeypatch.setattr(milktk.metadata, "version", installed_version)

    assert milktk._get_version() == "1.4.1"
    installed_version.assert_called_once_with("milktk")


def test_installed_metadata_does_not_need_source_files(source_project, monkeypatch):
    monkeypatch.setattr(milktk.metadata, "version", Mock(return_value="1.4.1"))

    assert not source_project.exists()
    assert milktk._get_version() == "1.4.1"


def test_uninstalled_source_checkout_uses_its_project_version(source_project, monkeypatch):
    source_project.write_text('[project]\nname = "milktk"\nversion = "2.3.4"\n', encoding="utf-8")
    monkeypatch.setattr(
        milktk.metadata, "version", Mock(side_effect=milktk.metadata.PackageNotFoundError("milktk"))
    )

    assert milktk._get_version() == "2.3.4"


@pytest.mark.parametrize(
    "source_text",
    [
        None,
        '[project]\nname = "unrelated-project"\nversion = "99.0.0"\n',
        '[project]\nname = "milktk"\n',
        '[project]\nname = "milktk"\nversion = ""\n',
        '[project]\nname = "milktk"\nversion = 123\n',
        'project = "not a project table"\n',
        "invalid TOML [",
    ],
)
def test_missing_or_invalid_source_version_reports_unknown(
    source_project, monkeypatch, source_text
):
    if source_text is not None:
        source_project.write_text(source_text, encoding="utf-8")
    monkeypatch.setattr(
        milktk.metadata, "version", Mock(side_effect=milktk.metadata.PackageNotFoundError("milktk"))
    )

    assert milktk._get_version() == "0+unknown"
