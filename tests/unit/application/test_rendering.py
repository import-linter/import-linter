from textwrap import dedent

import pytest
from grimp import ImportGraph

from importlinter.application import rendering
from importlinter.application.output import console
from importlinter.application.ports.reporting import Report
from importlinter.application.user_options import InvalidContractConfiguration
from importlinter.domain.contract import InvalidContractOptions
from tests.helpers.contracts import AlwaysFailsContract, AlwaysPassesContract


class TestRenderContractResultLine:
    """
    Covers the "(...)" suffix that follows a contract's KEPT/BROKEN result: the ignored
    imports count and the warnings count, combined into a single clause.
    """

    @pytest.mark.parametrize(
        "ignored_import_count, warning_messages, expected_line",
        [
            (0, [], "My contract KEPT"),
            (19, [], "My contract KEPT (19 ignored imports)"),
            (1, [], "My contract KEPT (1 ignored import)"),
            (0, ["A warning."], "My contract KEPT (1 warning)"),
            (0, ["One.", "Two."], "My contract KEPT (2 warnings)"),
            (19, ["A warning."], "My contract KEPT (19 ignored imports, 1 warning)"),
        ],
    )
    def test_kept_contract(self, ignored_import_count, warning_messages, expected_line):
        contract = AlwaysPassesContract(
            name="My contract",
            session_options={},
            contract_options={
                "ignored_import_count": ignored_import_count,
                "warnings": warning_messages,
            },
        )
        contract_check = contract.check(ImportGraph(), verbose=False)

        with console.capture() as capture:
            rendering.render_contract_result_line(contract, contract_check, duration=None)

        assert capture.get() == f"{expected_line}\n"

    def test_broken_contract_with_no_ignored_imports_or_warnings(self):
        contract = AlwaysFailsContract(name="My contract", session_options={}, contract_options={})
        contract_check = contract.check(ImportGraph(), verbose=False)

        with console.capture() as capture:
            rendering.render_contract_result_line(contract, contract_check, duration=None)

        assert capture.get() == "My contract BROKEN\n"


def test_render_exception_for_invalid_contract_configuration():
    # The square brackets check that user-supplied text isn't treated as Rich markup.
    exception = InvalidContractConfiguration(
        {"foo": "Unrecognized value '[/red]'.", "bar": "This is a required field."},
        contract='Contract "Layers [core]"',
        filename="config.toml",
    )

    with console.capture() as capture:
        rendering.render_exception(exception)

    assert capture.get() == (
        'Contract "Layers [core]" in config.toml is not configured correctly:\n'
        "    foo: Unrecognized value '[/red]'.\n"
        "    bar: This is a required field.\n"
    )


@pytest.mark.parametrize(
    "milliseconds, expected",
    [
        (0, "0.000s"),
        (1, "0.001s"),
        (532, "0.532s"),
        (999, "0.999s"),
        (1000, "1.0s"),
        (1234, "1.2s"),
        (9950, "9.9s"),
        (9999, "10.0s"),  # a bit ugly but not really worth fixing
        (10000, "10s"),
        (12400, "12s"),
    ],
)
def test_format_duration(milliseconds, expected):
    assert rendering.format_duration(milliseconds) == expected


class TestRenderReportQuiet:
    def test_all_kept_no_warnings_outputs_nothing(self):
        report = Report(graph=ImportGraph(), show_timings=True, graph_building_duration=5)
        contract = AlwaysPassesContract(
            name="My contract", session_options={}, contract_options={}
        )
        report.add_contract_check(contract, contract.check(ImportGraph(), verbose=False), 10)

        with console.capture() as capture:
            rendering.render_report(report, quiet=True)

        assert capture.get() == ""

    def test_broken_contract_outputs_only_broken_details(self):
        report = Report(graph=ImportGraph(), show_timings=False, graph_building_duration=5)
        kept = AlwaysPassesContract(name="Kept contract", session_options={}, contract_options={})
        broken = AlwaysFailsContract(
            name="Broken contract", session_options={}, contract_options={}
        )
        report.add_contract_check(kept, kept.check(ImportGraph(), verbose=False), 10)
        report.add_contract_check(broken, broken.check(ImportGraph(), verbose=False), 10)

        with console.capture() as capture:
            rendering.render_report(report, quiet=True)

        assert capture.get() == dedent(
            """\
            ----------------
            Broken contracts
            ----------------

            Broken contract
            ---------------

            This contract will always fail.
            """
        )

    def test_warnings_without_broken_contracts(self):
        report = Report(graph=ImportGraph(), show_timings=False, graph_building_duration=5)
        contract = AlwaysPassesContract(
            name="My contract",
            session_options={},
            contract_options={"warnings": ["A warning."]},
        )
        report.add_contract_check(contract, contract.check(ImportGraph(), verbose=False), 10)

        with console.capture() as capture:
            rendering.render_report(report, quiet=True)

        assert capture.get() == dedent(
            """\
            --------
            Warnings
            --------

            My contract
            -----------

            - A warning.
            """
        )

    def test_warnings_and_broken_contracts(self):
        report = Report(graph=ImportGraph(), show_timings=False, graph_building_duration=5)
        contract = AlwaysFailsContract(
            name="Broken contract",
            session_options={},
            contract_options={"warnings": ["A warning."]},
        )
        report.add_contract_check(contract, contract.check(ImportGraph(), verbose=False), 10)

        with console.capture() as capture:
            rendering.render_report(report, quiet=True)

        assert capture.get() == dedent(
            """\
            --------
            Warnings
            --------

            Broken contract
            ---------------

            - A warning.


            ----------------
            Broken contracts
            ----------------

            Broken contract
            ---------------

            This contract will always fail.
            """
        )

    def test_could_not_run_still_renders_errors(self):
        report = Report(graph=ImportGraph(), show_timings=False, graph_building_duration=5)
        report.add_invalid_contract_options(
            "My contract", InvalidContractOptions({"some_field": "Invalid value."})
        )

        with console.capture() as capture:
            rendering.render_report(report, quiet=True)

        assert capture.get() == dedent(
            """\
            Contract "My contract" is not configured correctly:
                some_field: Invalid value.
            """
        )
