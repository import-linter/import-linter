from pathlib import Path

import pytest

import importlinter
from importlinter import api
import importlinter.adapters
import importlinter.adapters.filesystem
from importlinter.application.user_options import InvalidUserOptions


@pytest.mark.parametrize(
    "config_directory, config_file, expected",
    (
        (
            "testpackage",
            "setup.cfg",
            dict(
                session_options={
                    "root_packages": ["testpackage"],
                    "include_external_packages": False,
                    "exclude_type_checking_imports": False,
                    "contract_types": [],
                },
                contracts_options=[
                    {
                        "name": "Test independence contract",
                        "id": "test-independence",
                        "type": "independence",
                        "modules": [
                            "testpackage.high.blue",
                            "testpackage.high.green",
                        ],
                        "ignored_imports": [
                            "testpackage.utils -> testpackage.high.green",
                            "testpackage.*.blue.* -> testpackage.indirect.*",
                        ],
                    }
                ],
            ),
        ),
        (
            "multipleroots",
            ".multiplerootskeptcontract.ini",
            dict(
                session_options={
                    "root_packages": ["rootpackageblue", "rootpackagegreen"],
                    "include_external_packages": False,
                    "exclude_type_checking_imports": False,
                    "contract_types": [],
                },
                contracts_options=[
                    {
                        "name": "Multiple roots kept contract",
                        "id": "multiple-roots",
                        "type": "forbidden",
                        "source_modules": "rootpackageblue.one.alpha",
                        "forbidden_modules": "rootpackagegreen.two",
                    }
                ],
            ),
        ),
        (
            "testpackage",
            ".setup.toml",
            dict(
                session_options={
                    "root_packages": ["testpackage"],
                    "include_external_packages": False,
                    "exclude_type_checking_imports": False,
                    "contract_types": [],
                },
                contracts_options=[
                    {
                        "name": "Test independence contract",
                        "type": "independence",
                        "modules": [
                            "testpackage.high.blue",
                            "testpackage.high.green",
                        ],
                        "ignored_imports": [
                            "testpackage.utils -> testpackage.high.green",
                            "testpackage.*.blue.* -> testpackage.indirect.*",
                        ],
                    }
                ],
            ),
        ),
        (
            "testpackage",
            "importlinter.toml",
            dict(
                session_options={
                    "root_packages": ["testpackage"],
                    "include_external_packages": False,
                    "exclude_type_checking_imports": False,
                    "contract_types": [],
                },
                contracts_options=[
                    {
                        "name": "Test independence contract",
                        "id": "test-independence",
                        "type": "independence",
                        "modules": [
                            "testpackage.high.blue",
                            "testpackage.high.green",
                        ],
                        "ignored_imports": [
                            "testpackage.utils -> testpackage.high.green",
                            "testpackage.*.blue.* -> testpackage.indirect.*",
                        ],
                    }
                ],
            ),
        ),
    ),
)
def test_read_config(config_directory, config_file, expected):
    this_directory = Path(__file__).parent
    config_filename = str(this_directory / ".." / "assets" / config_directory / config_file)

    result = api.read_configuration(config_filename)

    assert result == expected


def test_read_config_default_toml_filename(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "testpackage"\n', encoding="utf-8")
    (tmp_path / "importlinter.toml").write_text(
        'root_package = "testpackage"\n\n'
        "[[contracts]]\n"
        'id = "test-independence"\n'
        'name = "Test independence contract"\n'
        'type = "independence"\n'
        'modules = ["testpackage.high.blue", "testpackage.high.green"]\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = api.read_configuration()

    assert result == dict(
        session_options={
            "root_packages": ["testpackage"],
            "include_external_packages": False,
            "exclude_type_checking_imports": False,
            "contract_types": [],
        },
        contracts_options=[
            {
                "id": "test-independence",
                "name": "Test independence contract",
                "type": "independence",
                "modules": [
                    "testpackage.high.blue",
                    "testpackage.high.green",
                ],
            }
        ],
    )


# TOML is always encoded in UTF-8, no matter the platform. However, open() selects the default
# encoding based on the platform, which means that on Windows, a description like
#     Sätze müssen unabhängig von Blöcken sein
# shows up as
#     SÃ¤tze mÃ¼ssen unabhÃ¤ngig von BlÃ¶cken sein
# in the CLI output.
def test_read_config_toml_utf8_on_windows(monkeypatch):
    default_encoding = "cp1252"
    this_directory = Path(__file__).parent
    config_directory = "testpackage"
    config_file = ".unicode.toml"
    config_filename = str(this_directory / ".." / "assets" / config_directory / config_file)

    # It would be more correct to mock locale.getencoding() here, but open() doesn't actually
    # care about its return value, despite the docs making it sound like that would be the case.
    def mock_read(self, file_name, encoding) -> str:
        with open(file_name, encoding=encoding or default_encoding) as file:
            return file.read()

    monkeypatch.setattr(importlinter.adapters.filesystem.FileSystem, "read", mock_read)

    config_result = api.read_configuration(config_filename)
    result = config_result["contracts_options"][0]["name"]

    expected = "Cönträct tö tést µnícðde pœrs€ng"

    assert result == expected


def test_read_config_ini_utf8_on_windows(monkeypatch, tmp_path):
    default_encoding = "cp1252"
    config_file = tmp_path / ".importlinter"
    config_file.write_text(
        "[importlinter]\n"
        "root_package = testpackage\n"
        "[importlinter:contract:c1]\n"
        "name = Cönträct č 😂\n"
        "type = forbidden\n"
        "source_modules = testpackage.high\n"
        "forbidden_modules = testpackage.low\n",
        encoding="utf-8",
    )

    def mock_read(self, file_name, encoding=None) -> str:
        with open(file_name, encoding=encoding or default_encoding) as file:
            return file.read()

    monkeypatch.setattr(importlinter.adapters.filesystem.FileSystem, "read", mock_read)

    config_result = api.read_configuration(str(config_file))
    assert config_result["contracts_options"][0]["name"] == "Cönträct č 😂"


@pytest.mark.parametrize(
    "filename",
    (".importlinter", "pyproject.toml"),
)
def test_read_config_invalid_utf8_raises_clear_error(tmp_path, filename):
    config_file = tmp_path / filename
    config_file.write_bytes(b"[importlinter]\nname = '\xff'\n")

    with pytest.raises(
        InvalidUserOptions,
        match="Could not decode configuration file",
    ):
        api.read_configuration(str(config_file))


@pytest.mark.parametrize(
    "option_name",
    ("include_external_packages", "exclude_type_checking_imports"),
)
@pytest.mark.parametrize(
    "filename, contents_template",
    (
        (
            ".importlinter",
            "[importlinter]\nroot_package = testpackage\n{option} = yes\n",
        ),
        (
            "pyproject.toml",
            '[tool.importlinter]\nroot_package = "testpackage"\n{option} = "ture"\n',
        ),
        (
            "importlinter.toml",
            'root_package = "testpackage"\n{option} = 1\n',
        ),
    ),
)
def test_read_config_rejects_invalid_session_booleans(
    tmp_path, option_name, filename, contents_template
):
    config_file = tmp_path / filename
    config_file.write_text(contents_template.format(option=option_name), encoding="utf-8")

    with pytest.raises(InvalidUserOptions, match=f"Invalid '{option_name}'"):
        api.read_configuration(str(config_file))


@pytest.mark.parametrize(
    "filename, contents, expected_session_options",
    (
        (
            ".importlinter",
            "[importlinter]\n"
            "root_package = testpackage\n"
            "include_external_packages = TRUE\n"
            "exclude_type_checking_imports = False\n",
            {
                "root_packages": ["testpackage"],
                "include_external_packages": True,
                "exclude_type_checking_imports": False,
                "contract_types": [],
            },
        ),
        (
            "pyproject.toml",
            "[tool.importlinter]\n"
            'root_package = "testpackage"\n'
            "include_external_packages = true\n"
            'exclude_type_checking_imports = "FALSE"\n',
            {
                "root_packages": ["testpackage"],
                "include_external_packages": True,
                "exclude_type_checking_imports": False,
                "contract_types": [],
            },
        ),
        (
            "importlinter.toml",
            'root_package = "testpackage"\n'
            'include_external_packages = "TRUE"\n'
            "exclude_type_checking_imports = false\n",
            {
                "root_packages": ["testpackage"],
                "include_external_packages": True,
                "exclude_type_checking_imports": False,
                "contract_types": [],
            },
        ),
    ),
)
def test_read_config_parses_session_boolean_values(
    tmp_path, filename, contents, expected_session_options
):
    config_file = tmp_path / filename
    config_file.write_text(contents, encoding="utf-8")

    result = api.read_configuration(str(config_file))

    assert result["session_options"] == expected_session_options
