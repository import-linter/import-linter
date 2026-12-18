import re

import pytest

from importlinter.adapters.user_options import (
    IniFileUserOptionReader,
    TomlFileUserOptionReader,
)
from importlinter.application.app_config import settings
from importlinter.application.user_options import (
    InvalidUserOptions,
    SessionOptions,
    UserOptions,
)
from tests.adapters.filesystem import FakeFileSystem


@pytest.mark.parametrize("filename", ("setup.cfg", ".importlinter"))
@pytest.mark.parametrize(
    "contents, expected_options",
    (
        (
            """
            [something]
            # This file has no import-linter section.
            foo = 1
            bar = hello
            """,
            None,
        ),
        (
            """
            [something]
            foo = 1
            bar = hello

            [importlinter]
            root_package = mypackage
            foo = hello
            bar = 999
            """,
            UserOptions(
                session_options=SessionOptions.from_dict(
                    {"root_package": "mypackage", "foo": "hello", "bar": "999"}
                ),
                contracts_options=[],
            ),
        ),
        (
            """
            [importlinter]
            root_package = mypackage
            foo = hello

            [importlinter:contract:contract-one]
            name=Contract One
            key=value
            multiple_values=
                one
                two
                three
                foo.one -> foo.two

            [importlinter:contract:contract-two];
            name=Contract Two
            baz=3
            """,
            UserOptions(
                session_options=SessionOptions.from_dict(
                    {"root_package": "mypackage", "foo": "hello"}
                ),
                contracts_options=[
                    {
                        "name": "Contract One",
                        "id": "contract-one",
                        "key": "value",
                        "multiple_values": [
                            "one",
                            "two",
                            "three",
                            "foo.one -> foo.two",
                        ],
                    },
                    {"name": "Contract Two", "id": "contract-two", "baz": "3"},
                ],
            ),
        ),
    ),
)
def test_ini_file_reader(filename, contents, expected_options):
    settings.configure(
        FILE_SYSTEM=FakeFileSystem(
            content_map={f"/path/to/folder/{filename}": contents},
            working_directory="/path/to/folder",
        )
    )

    options = IniFileUserOptionReader().read_options()

    assert expected_options == options


@pytest.mark.parametrize(
    "passed_filename, expected_root_package",
    (
        (None, "green"),
        ("custom.ini", "blue"),
        ("deeper/custom.ini", "purple"),
        ("nonexistent.ini", FileNotFoundError()),
    ),
)
def test_respects_passed_filename(passed_filename, expected_root_package):
    settings.configure(
        FILE_SYSTEM=FakeFileSystem(
            content_map={
                "/path/to/folder/.importlinter": """
                        [importlinter]
                        root_package = green
                    """,
                "/path/to/folder/custom.ini": """
                        [importlinter]
                        root_package = blue
                    """,
                "/path/to/folder/deeper/custom.ini": """
                        [importlinter]
                        root_package = purple
                    """,
            },
            working_directory="/path/to/folder",
        )
    )
    reader = IniFileUserOptionReader()

    if isinstance(expected_root_package, Exception):
        with pytest.raises(
            expected_root_package.__class__, match=f"Could not find {passed_filename}."
        ):
            reader.read_options(config_filename=passed_filename)
    else:
        options = reader.read_options(config_filename=passed_filename)
        assert options == UserOptions(
            session_options=SessionOptions.from_dict({"root_package": expected_root_package}),
            contracts_options=[],
        )


@pytest.mark.parametrize(
    "contents, expected_options",
    (
        (
            """
            [something]
            # This file has no import-linter section.
            foo = 1
            bar = "hello"
            """,
            None,
        ),
        (
            """
            # Flat keys in pyproject.toml should be ignored without [tool.importlinter].
            root_package = "mypackage"
            """,
            None,
        ),
        (
            """
            [something]
            foo = 1
            bar = "hello"

            [tool.importlinter]
            root_package = "mypackage"
            foo = "hello"
            bar = 999
            """,
            UserOptions(
                session_options=SessionOptions.from_dict(
                    {"root_package": "mypackage", "foo": "hello", "bar": 999}
                ),
                contracts_options=[],
            ),
        ),
        (
            """
            [tool.importlinter]
            root_package = "mypackage"
            foo = "hello"
            include_external_packages = true
            exclude_type_checking_imports = true

            [[tool.importlinter.contracts]]
            id = "contract-one"
            name = "Contract One"
            key = "value"
            multiple_values = [
                "one",
                "two",
                "three",
                "foo.one -> foo.two",
            ]

            [[tool.importlinter.contracts]]
            name = "Contract Two"
            baz = 3
            """,
            UserOptions(
                session_options=SessionOptions.from_dict(
                    {
                        "root_package": "mypackage",
                        "foo": "hello",
                        "include_external_packages": True,
                        "exclude_type_checking_imports": True,
                    }
                ),
                contracts_options=[
                    {
                        "name": "Contract One",
                        "id": "contract-one",
                        "key": "value",
                        "multiple_values": [
                            "one",
                            "two",
                            "three",
                            "foo.one -> foo.two",
                        ],
                    },
                    {"name": "Contract Two", "baz": 3},
                ],
            ),
        ),
    ),
)
def test_toml_file_reader(contents, expected_options):
    settings.configure(
        FILE_SYSTEM=FakeFileSystem(
            content_map={"/path/to/folder/pyproject.toml": contents},
            working_directory="/path/to/folder",
        )
    )

    options = TomlFileUserOptionReader().read_options()
    assert expected_options == options


@pytest.mark.parametrize(
    "reader_class, filename",
    (
        (IniFileUserOptionReader, ".importlinter"),
        (TomlFileUserOptionReader, "pyproject.toml"),
    ),
)
def test_reader_wraps_unicode_decode_error(monkeypatch, reader_class, filename):
    settings.configure(
        FILE_SYSTEM=FakeFileSystem(
            content_map={f"/path/to/folder/{filename}": ""},
            working_directory="/path/to/folder",
        )
    )

    def raise_decode_error(self, file_name, encoding=None):
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")

    monkeypatch.setattr(FakeFileSystem, "read", raise_decode_error)

    with pytest.raises(
        InvalidUserOptions,
        match=r"Could not decode configuration file '/path/to/folder/" + filename + r"' as UTF-8",
    ):
        reader_class().read_options()


@pytest.mark.parametrize(
    "contents, expected_options",
    (
        ("# Empty TOML file.", None),
        (
            """
            [tool.importlinter]
            """,
            None,
        ),
        (
            """
            root_package = "mypackage"
            foo = "hello"
            include_external_packages = true
            exclude_type_checking_imports = false

            [[contracts]]
            id = "contract-one"
            name = "Contract One"
            key = "value"
            as_packages = false
            multiple_values = [
                "one",
                "two",
                "three",
                "foo.one -> foo.two",
            ]

            [[contracts]]
            name = "Contract Two"
            baz = 3
            """,
            UserOptions(
                session_options=SessionOptions.from_dict(
                    {
                        "root_package": "mypackage",
                        "foo": "hello",
                        "include_external_packages": True,
                        "exclude_type_checking_imports": False,
                    }
                ),
                contracts_options=[
                    {
                        "name": "Contract One",
                        "id": "contract-one",
                        "key": "value",
                        "as_packages": "False",
                        "multiple_values": [
                            "one",
                            "two",
                            "three",
                            "foo.one -> foo.two",
                        ],
                    },
                    {"name": "Contract Two", "baz": 3},
                ],
            ),
        ),
        (
            """
            [tool.importlinter]
            root_package = "mypackage"
            foo = "hello"
            include_external_packages = true

            [[tool.importlinter.contracts]]
            name = "Contract One"
            baz = 3
            """,
            UserOptions(
                session_options=SessionOptions.from_dict(
                    {
                        "root_package": "mypackage",
                        "foo": "hello",
                        "include_external_packages": True,
                    }
                ),
                contracts_options=[
                    {"name": "Contract One", "baz": 3},
                ],
            ),
        ),
    ),
)
def test_dedicated_toml_file_reader(contents, expected_options):
    settings.configure(
        FILE_SYSTEM=FakeFileSystem(
            content_map={"/path/to/folder/importlinter.toml": contents},
            working_directory="/path/to/folder",
        )
    )

    options = TomlFileUserOptionReader().read_options()
    assert expected_options == options


def test_toml_reader_falls_back_from_pyproject_without_importlinter_section():
    settings.configure(
        FILE_SYSTEM=FakeFileSystem(
            content_map={
                "/path/to/folder/pyproject.toml": """
                    [project]
                    name = "mypackage"
                """,
                "/path/to/folder/importlinter.toml": """
                    root_package = "mypackage"
                """,
            },
            working_directory="/path/to/folder",
        )
    )

    options = TomlFileUserOptionReader().read_options()
    assert options == UserOptions(
        session_options=SessionOptions.from_dict({"root_package": "mypackage"}),
        contracts_options=[],
    )


@pytest.mark.parametrize(
    "passed_filename, expected_root_package",
    (
        ("flat.toml", "blue"),
        ("nested.toml", "purple"),
        ("nonexistent.toml", FileNotFoundError()),
    ),
)
def test_toml_reader_respects_passed_filename(passed_filename, expected_root_package):
    settings.configure(
        FILE_SYSTEM=FakeFileSystem(
            content_map={
                "/path/to/folder/flat.toml": """
                    root_package = "blue"
                """,
                "/path/to/folder/nested.toml": """
                    [tool.importlinter]
                    root_package = "purple"
                """,
            },
            working_directory="/path/to/folder",
        )
    )
    reader = TomlFileUserOptionReader()

    if isinstance(expected_root_package, Exception):
        with pytest.raises(
            expected_root_package.__class__, match=f"Could not find {passed_filename}."
        ):
            reader.read_options(config_filename=passed_filename)
    else:
        options = reader.read_options(config_filename=passed_filename)
        assert options == UserOptions(
            session_options=SessionOptions.from_dict({"root_package": expected_root_package}),
            contracts_options=[],
        )


@pytest.mark.parametrize(
    "passed_filename", ("pyproject.ci.toml", "other.toml", "PyProject.toml", "pyproject.toml")
)
def test_toml_reader_ignores_unrelated_toml_files(passed_filename):
    settings.configure(
        FILE_SYSTEM=FakeFileSystem(
            content_map={
                f"/path/to/folder/{passed_filename}": """
                    [project]
                    name = "mypackage"

                    [tool.ruff]
                    line-length = 100
                """,
            },
            working_directory="/path/to/folder",
        )
    )

    options = TomlFileUserOptionReader().read_options(config_filename=passed_filename)

    assert options is None


@pytest.mark.parametrize(
    "filename, contents",
    (
        (
            "importlinter.toml",
            'root_package = "mypackage"\n\n[contracts.one]\nname = "x"\ntype = "layers"\n',
        ),
        ("importlinter.toml", 'root_package = "mypackage"\ncontracts = ["one", "two"]\n'),
        ("pyproject.toml", '[tool.importlinter.contracts.one]\nname = "x"\ntype = "layers"\n'),
        ("pyproject.toml", '[tool.importlinter]\ncontracts = "one"\n'),
    ),
)
def test_toml_reader_rejects_contracts_that_are_not_an_array_of_tables(filename, contents):
    settings.configure(
        FILE_SYSTEM=FakeFileSystem(
            content_map={f"/path/to/folder/{filename}": contents},
            working_directory="/path/to/folder",
        )
    )

    with pytest.raises(
        InvalidUserOptions,
        match=r"Invalid 'contracts' in '/path/to/folder/"
        + filename
        + r"': expected an array of tables",
    ):
        TomlFileUserOptionReader().read_options()


@pytest.mark.parametrize(
    "reader_class, filename, contents",
    (
        (
            IniFileUserOptionReader,
            ".importlinter",
            "[importlinter]\nroot_package = mypackage\ninclude_external_packages = ture\n",
        ),
        (
            TomlFileUserOptionReader,
            "importlinter.toml",
            'root_package = "mypackage"\ninclude_external_packages = "ture"\n',
        ),
    ),
)
def test_invalid_session_boolean_error_includes_filename(reader_class, filename, contents):
    settings.configure(
        FILE_SYSTEM=FakeFileSystem(
            content_map={f"/path/to/folder/{filename}": contents},
            working_directory="/path/to/folder",
        )
    )

    with pytest.raises(
        InvalidUserOptions,
        match=re.escape(
            f"Invalid 'include_external_packages' in /path/to/folder/{filename}: "
            "Could not parse a boolean from 'ture'."
        ),
    ):
        reader_class().read_options()
