import io
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from importlinter import __version__, cli
from importlinter.application import output

this_directory = Path(__file__).parent
assets_directory = this_directory / ".." / "assets"

testpackage_directory = assets_directory / "testpackage"
multipleroots_directory = assets_directory / "multipleroots"
unmatched_ignore_imports_directory = testpackage_directory / "unmatched_ignored_imports_alerting"
namespace_packages_directory = assets_directory / "namespacepackages"
cyclicpackage_directory = assets_directory / "cycles"
privatemodules_directory = assets_directory / "privatemodules"

# Add namespace packages to Python path
sys.path.extend(
    [str(namespace_packages_directory / location) for location in ("locationone", "locationtwo")],
)


@pytest.mark.parametrize(
    "working_directory, config_filename, expected_result",
    (
        (testpackage_directory, None, cli.EXIT_STATUS_SUCCESS),
        (testpackage_directory, ".brokencontract.ini", cli.EXIT_STATUS_ERROR),
        (testpackage_directory, ".malformedcontract.ini", cli.EXIT_STATUS_ERROR),
        (testpackage_directory, ".customkeptcontract.ini", cli.EXIT_STATUS_SUCCESS),
        (testpackage_directory, ".externalbrokencontract.ini", cli.EXIT_STATUS_ERROR),
        (
            multipleroots_directory,
            ".multiplerootskeptcontract.ini",
            cli.EXIT_STATUS_SUCCESS,
        ),
        (
            multipleroots_directory,
            ".multiplerootsbrokencontract.ini",
            cli.EXIT_STATUS_ERROR,
        ),
        (testpackage_directory, ".setup.toml", cli.EXIT_STATUS_SUCCESS),
        (testpackage_directory, ".customkeptcontract.toml", cli.EXIT_STATUS_SUCCESS),
        (testpackage_directory, ".externalkeptcontract.ini", cli.EXIT_STATUS_SUCCESS),
        (testpackage_directory, ".externalkeptcontract.toml", cli.EXIT_STATUS_SUCCESS),
        # Unmatched ignore imports alerting.
        # The return value depends on what this is set to.
        (
            testpackage_directory,
            str(unmatched_ignore_imports_directory / "unspecified.ini"),
            cli.EXIT_STATUS_ERROR,
        ),
        (
            testpackage_directory,
            str(unmatched_ignore_imports_directory / "error.ini"),
            cli.EXIT_STATUS_ERROR,
        ),
        (
            testpackage_directory,
            str(unmatched_ignore_imports_directory / "warn.ini"),
            cli.EXIT_STATUS_SUCCESS,
        ),
        (
            testpackage_directory,
            str(unmatched_ignore_imports_directory / "none.ini"),
            cli.EXIT_STATUS_SUCCESS,
        ),
        # Namespace packages
        (namespace_packages_directory, "keptcontract_portion.ini", cli.EXIT_STATUS_SUCCESS),
        (namespace_packages_directory, "keptcontract_namespace.ini", cli.EXIT_STATUS_SUCCESS),
        (namespace_packages_directory, "brokencontract_portion.ini", cli.EXIT_STATUS_ERROR),
        (namespace_packages_directory, "brokencontract_namespace.ini", cli.EXIT_STATUS_ERROR),
        # Type checking imports
        (testpackage_directory, ".typecheckkeptcontract.ini", cli.EXIT_STATUS_SUCCESS),
        (testpackage_directory, ".typecheckbrokencontract.ini", cli.EXIT_STATUS_ERROR),
        # Private modules
        (privatemodules_directory, ".keptcontract.ini", cli.EXIT_STATUS_SUCCESS),
        (privatemodules_directory, ".brokencontract.ini", cli.EXIT_STATUS_ERROR),
        # Acyclic siblings
        (cyclicpackage_directory, ".keptcontract.ini", cli.EXIT_STATUS_SUCCESS),
        (cyclicpackage_directory, ".brokencontract.ini", cli.EXIT_STATUS_ERROR),
    ),
)
def test_lint_imports(working_directory, config_filename, expected_result):
    os.chdir(working_directory)

    if config_filename:
        result = cli.lint_imports(config_filename=config_filename)
    else:
        result = cli.lint_imports()

    assert expected_result == result


def test_lint_imports_exits_cleanly_with_invalid_contract_options(tmp_path):
    # Run in a subprocess: the regression this guards against (an unclosed progress-tracking
    # generator failing to join its thread) only shows up at interpreter shutdown.
    config = tmp_path / ".importlinter"
    config.write_text(
        "[importlinter]\n"
        "root_package = testpackage\n\n"
        "[importlinter:contract:one]\n"
        "name = Contract with a misspelt option\n"
        "type = acyclic_siblings\n"
        "ancestores = testpackage\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        ["lint-imports", str(config), "--no-cache"],
        capture_output=True,
        cwd=testpackage_directory,
    )

    assert result.returncode == cli.EXIT_STATUS_ERROR
    assert b"is not configured correctly" in result.stdout
    assert b"Exception ignored" not in result.stderr
    assert b"Traceback" not in result.stderr


def test_lint_imports_renders_broken_contract_guidance_for_broken_contract(capsys):
    os.chdir(testpackage_directory)

    result = cli.lint_imports(config_filename=".brokencontractguidance.ini")

    assert cli.EXIT_STATUS_ERROR == result
    captured = capsys.readouterr()
    assert "Use the testpackage.high top-level interface." in captured.out
    assert "More information here: http://docs.example.com/high" in captured.out


def test_lint_imports_renders_private_modules_contract_violations(capsys):
    os.chdir(privatemodules_directory)

    result = cli.lint_imports(config_filename=".brokencontract.ini")

    assert cli.EXIT_STATUS_ERROR == result
    captured = capsys.readouterr()
    assert "Private modules may only be imported from within their parent package:" in captured.out
    assert "- privatepackage.bar.uses_secret -> privatepackage.foo._secret (l.1)" in captured.out
    assert "privatepackage.foo.public" not in captured.out


def test_lint_imports_raises_clear_error_when_root_package_is_single_file(capsys):
    os.chdir(testpackage_directory)

    result = cli.lint_imports(config_filename=".singlefilemodulecontract.ini")

    assert cli.EXIT_STATUS_ERROR == result
    captured = capsys.readouterr()
    assert "'single_file_module' is a module, not a package" in captured.out


def test_lint_imports_rejects_duplicate_layers(tmp_path, monkeypatch):
    config = tmp_path / ".importlinter"
    config.write_text(
        "[importlinter]\n"
        "root_package = testpackage\n"
        "[importlinter:contract:layers]\n"
        "name = Duplicate layers\n"
        "type = layers\n"
        "layers =\n"
        "    testpackage.high\n"
        "    testpackage.low : testpackage.high\n"
    )
    monkeypatch.chdir(testpackage_directory)

    result = CliRunner().invoke(cli.lint_imports_command, ["--config", str(config)])

    assert result.exit_code == cli.EXIT_STATUS_ERROR
    assert "Modules cannot be in more than one layer:" in result.output
    assert "'testpackage.high'." in result.output
    assert "Traceback" not in result.output


def test_lint_imports_rejects_nested_layers(tmp_path, monkeypatch):
    config = tmp_path / ".importlinter"
    config.write_text(
        "[importlinter]\n"
        "root_package = testpackage\n"
        "[importlinter:contract:layers]\n"
        "name = Nested layers\n"
        "type = layers\n"
        "layers =\n"
        "    testpackage\n"
        "    testpackage.high\n"
    )
    monkeypatch.chdir(testpackage_directory)

    result = CliRunner().invoke(cli.lint_imports_command, ["--config", str(config)])

    assert result.exit_code == cli.EXIT_STATUS_ERROR
    assert "Layers cannot contain other layers:" in result.output
    assert "'testpackage' contains" in result.output
    assert "'testpackage.high'" in result.output
    assert "Traceback" not in result.output


def test_lint_imports_reports_unrecognized_contract_type(tmp_path, monkeypatch):
    config = tmp_path / ".importlinter"
    config.write_text(
        "[importlinter]\n"
        "root_package = testpackage\n"
        "[importlinter:contract:bad]\n"
        "name = Bad contract\n"
        "type = layer\n"
    )
    monkeypatch.chdir(testpackage_directory)

    result = CliRunner().invoke(cli.lint_imports_command, [str(config), "--no-logo"])

    assert result.exit_code == cli.EXIT_STATUS_ERROR
    normalized_output = " ".join(result.output.split())
    assert "Contract 'Bad contract' in" in normalized_output
    assert "has unrecognized contract type 'layer'." in normalized_output
    assert "Did you mean 'layers'?" in normalized_output
    assert "Available contract types:" in normalized_output
    assert "layers" in normalized_output
    assert "Traceback" not in normalized_output


@pytest.mark.parametrize("raw_type, expected_type", (("123", "123"), ('["layers"]', "['layers']")))
def test_lint_imports_reports_non_string_toml_contract_type(
    tmp_path, monkeypatch, raw_type, expected_type
):
    config = tmp_path / "importlinter.toml"
    config.write_text(
        f'root_package = "testpackage"\n[[contracts]]\nname = "Bad contract"\ntype = {raw_type}\n'
    )
    monkeypatch.chdir(testpackage_directory)

    result = CliRunner().invoke(cli.lint_imports_command, [str(config), "--no-logo"])

    assert result.exit_code == cli.EXIT_STATUS_ERROR
    normalized_output = " ".join(result.output.split())
    assert "Contract 'Bad contract' in" in normalized_output
    assert f"has unrecognized contract type '{expected_type}'." in normalized_output
    assert "Available contract types:" in normalized_output
    assert "not iterable" not in normalized_output
    assert "unhashable" not in normalized_output
    assert "Traceback" not in normalized_output


class TestMultipleConfigFiles:
    @pytest.mark.parametrize("command", (cli.lint_imports_command, cli.lint_command))
    def test_checks_contracts_from_all_files(self, command, monkeypatch):
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(
            command, [".brokencontract.ini", ".customkeptcontract.ini", "--no-logo"]
        )

        assert result.exit_code == cli.EXIT_STATUS_ERROR
        assert "Expected broken contract BROKEN" in result.output
        assert "Custom kept contract KEPT" in result.output
        assert "Contracts: 1 kept, 1 broken." in result.output
        # Both files have the same top level configuration, so they share a single graph,
        # and no breakdown table is shown.
        assert "Config files" not in result.output

    def test_builds_a_graph_for_each_distinct_top_level_configuration(self, monkeypatch):
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(
            cli.lint_imports_command,
            [
                ".customkeptcontract.ini",
                ".typecheckkeptcontract.ini",
                ".customkeptcontract.toml",
                "--no-logo",
                "--show-timings",
            ],
        )

        assert result.exit_code == cli.EXIT_STATUS_SUCCESS, result.output
        assert "Total 3 config files, 2 import graphs." in result.output
        assert "Contracts: 3 kept, 0 broken." in result.output

    def test_config_option_can_be_combined_with_positional_files(self, monkeypatch):
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(
            cli.lint_imports_command,
            ["--config", ".customkeptcontract.ini", ".typecheckkeptcontract.ini", "--no-logo"],
        )

        assert result.exit_code == cli.EXIT_STATUS_SUCCESS, result.output
        assert "Contracts: 2 kept, 0 broken." in result.output
        assert "DeprecationWarning: The option 'config' is deprecated" in result.output

    def test_ambiguous_contract_id_suggests_filenames(self, monkeypatch):
        monkeypatch.chdir(testpackage_directory)

        # Both files have a contract with the id "one".
        result = CliRunner().invoke(
            cli.lint_imports_command,
            [".brokencontract.ini", ".customkeptcontract.ini", "--contract=one", "--no-logo"],
        )

        assert result.exit_code == cli.EXIT_STATUS_ERROR
        assert "Multiple contracts found with the id 'one'." in result.output
        assert "--contract=.brokencontract.ini:one" in result.output
        assert "--contract=.customkeptcontract.ini:one" in result.output

    def test_contract_id_qualified_with_filename(self, monkeypatch):
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(
            cli.lint_imports_command,
            [
                ".brokencontract.ini",
                ".customkeptcontract.ini",
                "--contract=.customkeptcontract.ini:one",
                "--no-logo",
            ],
        )

        assert result.exit_code == cli.EXIT_STATUS_SUCCESS, result.output
        assert "Custom kept contract KEPT" in result.output
        assert "Expected broken contract" not in result.output

    def test_missing_file_errors(self, monkeypatch):
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(
            cli.lint_imports_command,
            [".customkeptcontract.ini", ".doesnotexist.ini", "--no-logo"],
        )

        assert result.exit_code == cli.EXIT_STATUS_ERROR
        assert "Could not find .doesnotexist.ini." in result.output


@pytest.mark.parametrize("is_debug_mode", (True, False))
def test_lint_imports_debug_mode(is_debug_mode):
    os.chdir(testpackage_directory)

    kwargs = dict(config_filename=".nonexistentcontract.ini", is_debug_mode=is_debug_mode)
    if is_debug_mode:
        with pytest.raises(FileNotFoundError):
            cli.lint_imports(**kwargs)
    else:
        assert cli.EXIT_STATUS_ERROR == cli.lint_imports(**kwargs)


def test_show_timings_smoke_test():
    os.chdir(testpackage_directory)
    assert cli.EXIT_STATUS_SUCCESS == cli.lint_imports(show_timings=True)


def test_no_logo_smoke_test():
    os.chdir(testpackage_directory)
    assert cli.EXIT_STATUS_SUCCESS == cli.lint_imports(no_logo=True)


@pytest.mark.parametrize("verbose", (True, False))
def test_logging_configuration_respects_verbose_flag(verbose, capsys):
    os.chdir(testpackage_directory)

    cli.lint_imports(verbose=verbose)

    captured = capsys.readouterr()

    # N.B. "Wrote data cache file" is logged by Grimp.
    assert ("Wrote data cache file" in captured.out) == verbose


class TestQuietFlag:
    @pytest.mark.parametrize("command", (cli.lint_imports_command, cli.lint_command))
    @pytest.mark.parametrize("flag", ("--quiet", "-q"))
    def test_kept_contract_outputs_nothing(self, command, flag, monkeypatch):
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(command, [flag, "--no-cache", ".customkeptcontract.ini"])

        assert result.exit_code == cli.EXIT_STATUS_SUCCESS
        assert result.output == ""

    @pytest.mark.parametrize("command", (cli.lint_imports_command, cli.lint_command))
    def test_broken_contract_outputs_only_broken_details(self, command, monkeypatch):
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(command, ["--quiet", "--no-cache", ".brokencontract.ini"])

        assert result.exit_code == cli.EXIT_STATUS_ERROR
        assert "Broken contracts" in result.output
        assert "Expected broken contract" in result.output
        assert "Analyzed" not in result.output
        assert "Contracts:" not in result.output
        assert "Import Linter" not in result.output

    def test_error_still_outputs_without_logo(self, monkeypatch):
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(
            cli.lint_imports_command, ["--quiet", "--no-cache", ".nonexistentcontract.ini"]
        )

        assert result.exit_code == cli.EXIT_STATUS_ERROR
        assert "Could not find .nonexistentcontract.ini." in result.output
        assert "Import Linter" not in result.output

    @pytest.mark.parametrize("command", (cli.lint_imports_command, cli.lint_command))
    def test_cannot_combine_quiet_and_verbose(self, command, monkeypatch):
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(
            command, ["--quiet", "--verbose", "--no-cache", ".customkeptcontract.ini"]
        )

        assert result.exit_code == 2
        assert "Cannot use --quiet and --verbose together." in result.output


@pytest.mark.parametrize("command", (cli.lint_imports_command, cli.import_linter))
def test_versions(command):
    runner = CliRunner()
    result = runner.invoke(command, ["--version"])

    assert result.output == f"import-linter {__version__}\n"


def test_windows_terminal_encoding_smoke_test():
    default_windows_terminal_encoding = "cp1252"
    console = output.Console(
        file=io.TextIOWrapper(
            io.BytesIO(),
            encoding=default_windows_terminal_encoding,
        )
    )
    os.chdir(testpackage_directory)

    with patch.object(output, "console", console):
        cli.lint_imports()


class TestSessionBooleanValidation:
    @pytest.mark.parametrize(
        "value, expected_exit_code",
        (
            ("TrUe", cli.EXIT_STATUS_SUCCESS),
            ("FaLsE", cli.EXIT_STATUS_ERROR),
        ),
    )
    def test_ini_exclude_type_checking_imports_case_variants(
        self, tmp_path, monkeypatch, value, expected_exit_code
    ):
        config = tmp_path / ".importlinter"
        config.write_text(
            "[importlinter]\n"
            "root_package = testpackage\n"
            f"exclude_type_checking_imports = {value}\n"
            "[importlinter:contract:one]\n"
            "name = Type checking contract\n"
            "type = forbidden\n"
            "source_modules = testpackage.high.blue.one\n"
            "forbidden_modules = testpackage.high.blue.two\n",
            encoding="utf-8",
        )
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(
            cli.lint_imports_command, [str(config), "--no-logo", "--no-cache"]
        )

        assert result.exit_code == expected_exit_code, result.output
        if expected_exit_code == cli.EXIT_STATUS_SUCCESS:
            assert "Type checking contract KEPT" in result.output
        else:
            assert "Type checking contract BROKEN" in result.output
            assert (
                "testpackage.high.blue.one is not allowed to import testpackage.high.blue.two"
                in result.output
            )

    @pytest.mark.parametrize(
        "filename, template",
        (
            (
                "pyproject.toml",
                "[tool.importlinter]\n"
                'root_package = "testpackage"\n'
                "include_external_packages = {value}\n\n"
                "[[tool.importlinter.contracts]]\n"
                'name = "External contract"\n'
                'type = "forbidden"\n'
                'source_modules = ["testpackage.high.blue"]\n'
                'forbidden_modules = ["sqlalchemy"]\n',
            ),
            (
                "importlinter.toml",
                'root_package = "testpackage"\n'
                "include_external_packages = {value}\n\n"
                "[[contracts]]\n"
                'name = "External contract"\n'
                'type = "forbidden"\n'
                'source_modules = ["testpackage.high.blue"]\n'
                'forbidden_modules = ["sqlalchemy"]\n',
            ),
        ),
    )
    @pytest.mark.parametrize(
        "value, expected_exit_code",
        (
            ('"TrUe"', cli.EXIT_STATUS_SUCCESS),
            ('"FaLsE"', cli.EXIT_STATUS_ERROR),
        ),
    )
    def test_toml_include_external_packages_native_and_string_variants(
        self, tmp_path, monkeypatch, filename, template, value, expected_exit_code
    ):
        config = tmp_path / filename
        config.write_text(template.format(value=value), encoding="utf-8")
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(
            cli.lint_imports_command, [str(config), "--no-logo", "--no-cache"]
        )

        assert result.exit_code == expected_exit_code, result.output
        if expected_exit_code == cli.EXIT_STATUS_SUCCESS:
            assert "External contract KEPT" in result.output
        else:
            assert (
                "The top level configuration must have include_external_packages=True"
                in result.output
            )

    @pytest.mark.parametrize(
        "option_name",
        ("include_external_packages", "exclude_type_checking_imports"),
    )
    @pytest.mark.parametrize(
        "invalid_value, expected_detail",
        (
            ("treu", "Could not parse a boolean from 'treu'."),
            ("yes", "Could not parse a boolean from 'yes'."),
            ("1", "Could not parse a boolean from '1'."),
        ),
    )
    def test_ini_rejects_invalid_session_boolean(
        self, tmp_path, monkeypatch, option_name, invalid_value, expected_detail
    ):
        config = tmp_path / ".importlinter"
        config.write_text(
            "[importlinter]\n"
            "root_package = testpackage\n"
            f"{option_name} = {invalid_value}\n"
            "[importlinter:contract:one]\n"
            "name = Kept\n"
            "type = forbidden\n"
            "source_modules = testpackage.high.blue.one\n"
            "forbidden_modules = testpackage.low\n",
            encoding="utf-8",
        )
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(
            cli.lint_imports_command, [str(config), "--no-logo", "--no-cache"]
        )

        assert result.exit_code == cli.EXIT_STATUS_ERROR
        assert f"Invalid '{option_name}'" in result.output
        assert expected_detail in result.output
        assert "Traceback" not in result.output

    @pytest.mark.parametrize(
        "option_name",
        ("include_external_packages", "exclude_type_checking_imports"),
    )
    @pytest.mark.parametrize(
        "toml_literal, expected_detail",
        (
            ('"treu"', "Could not parse a boolean from 'treu'."),
            ('"yes"', "Could not parse a boolean from 'yes'."),
            ("1", "Could not parse a boolean from '1'."),
        ),
    )
    @pytest.mark.parametrize(
        "filename, header, contract_header",
        (
            ("pyproject.toml", "[tool.importlinter]", "[[tool.importlinter.contracts]]"),
            ("importlinter.toml", "", "[[contracts]]"),
        ),
    )
    def test_toml_rejects_invalid_session_boolean(
        self,
        tmp_path,
        monkeypatch,
        option_name,
        toml_literal,
        expected_detail,
        filename,
        header,
        contract_header,
    ):
        config = tmp_path / filename
        prefix = f"{header}\n" if header else ""
        config.write_text(
            f"{prefix}"
            'root_package = "testpackage"\n'
            f"{option_name} = {toml_literal}\n\n"
            f"{contract_header}\n"
            'name = "Kept"\n'
            'type = "forbidden"\n'
            'source_modules = ["testpackage.high.blue.one"]\n'
            'forbidden_modules = ["testpackage.low"]\n',
            encoding="utf-8",
        )
        monkeypatch.chdir(testpackage_directory)

        result = CliRunner().invoke(
            cli.lint_imports_command, [str(config), "--no-logo", "--no-cache"]
        )

        assert result.exit_code == cli.EXIT_STATUS_ERROR
        assert f"Invalid '{option_name}'" in result.output
        assert expected_detail in result.output
        assert "Traceback" not in result.output
