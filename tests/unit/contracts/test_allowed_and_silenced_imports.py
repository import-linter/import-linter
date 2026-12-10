"""
Tests for the allowed_imports and silenced_imports options, shared by all the built-in contracts.
"""

from typing import Any

import pytest
from grimp import ImportGraph

from importlinter.configuration import settings
from importlinter.contracts.acyclic_siblings import AcyclicSiblingsContract
from importlinter.contracts.forbidden import ForbiddenContract
from importlinter.contracts.independence import IndependenceContract
from importlinter.contracts.layers import LayersContract
from importlinter.contracts.private_modules import PrivateModulesContract
from importlinter.contracts.protected import ProtectedContract
from importlinter.domain.contract import Contract, InvalidContractOptions
from importlinter.domain.helpers import MissingImport
from tests.adapters.timing import FakeTimer

# Each contract below is broken by exactly these two imports.
FROM_A = "mypackage.a -> mypackage.x._y"
FROM_C = "mypackage.c -> mypackage.x._y"
UNMATCHED = "mypackage.a -> mypackage.nonexistent"

IGNORE_IMPORTS_DEPRECATION_WARNING = (
    "The 'ignore_imports' option is deprecated. Use 'silenced_imports' instead. If any of these "
    "imports are part of the intended design, rather than technical debt, list them under "
    "'allowed_imports' instead."
)
ALERTING_DEPRECATION_WARNING = (
    "The 'unmatched_ignore_imports_alerting' option is deprecated. "
    "Use 'unmatched_import_expression_alerting' instead."
)


CONTRACT_CASES = [
    pytest.param(
        (
            ForbiddenContract,
            {
                "source_modules": ["mypackage.a", "mypackage.c"],
                "forbidden_modules": ["mypackage.x"],
            },
            [],
        ),
        id="forbidden",
    ),
    pytest.param(
        (ProtectedContract, {"protected_modules": ["mypackage.x"], "allowed_importers": []}, []),
        id="protected",
    ),
    pytest.param(
        (IndependenceContract, {"modules": ["mypackage.a", "mypackage.c", "mypackage.x"]}, []),
        id="independence",
    ),
    pytest.param(
        (LayersContract, {"layers": ["mypackage.x", "mypackage.a", "mypackage.c"]}, []),
        id="layers",
    ),
    pytest.param((PrivateModulesContract, {}, []), id="private_modules"),
    pytest.param(
        (
            AcyclicSiblingsContract,
            {"ancestors": ["mypackage"]},
            # Make each of the two imports part of a cycle.
            [("mypackage.x", "mypackage.a"), ("mypackage.x", "mypackage.c")],
        ),
        id="acyclic_siblings",
    ),
]


@pytest.fixture(scope="module", autouse=True)
def configure():
    settings.configure(TIMER=FakeTimer())


@pytest.fixture(params=CONTRACT_CASES)
def contract_case(request):
    return request.param


def _build_graph(extra_imports: list[tuple[str, str]]) -> ImportGraph:
    graph = ImportGraph()
    for module in ("mypackage", "mypackage.a", "mypackage.c", "mypackage.x", "mypackage.x._y"):
        graph.add_module(module)
    for importer, imported in [
        ("mypackage.a", "mypackage.x._y"),
        ("mypackage.c", "mypackage.x._y"),
        *extra_imports,
    ]:
        graph.add_import(
            importer=importer,
            imported=imported,
            line_number=1,
            line_contents=f"import {imported}",
        )
    return graph


def _build_contract(contract_case, **options: Any) -> Contract:
    contract_class, base_options, _ = contract_case
    return contract_class(
        name="My contract",
        session_options={"root_packages": ["mypackage"]},
        contract_options={**base_options, **options},
    )


def _check(contract_case, **options: Any):
    contract = _build_contract(contract_case, **options)
    _, _, extra_imports = contract_case
    return contract, contract.check(_build_graph(extra_imports), verbose=False)


def test_broken_without_allowed_or_silenced_imports(contract_case):
    _, check = _check(contract_case)

    assert not check.kept
    assert check.silenced_import_count == 0


@pytest.mark.parametrize(
    "options, expected_silenced_import_count",
    [
        pytest.param({"allowed_imports": [FROM_A, FROM_C]}, 0, id="allowed"),
        pytest.param({"silenced_imports": [FROM_A, FROM_C]}, 2, id="silenced"),
        pytest.param(
            {"allowed_imports": [FROM_A], "silenced_imports": [FROM_C]},
            1,
            id="allowed-and-silenced",
        ),
        pytest.param(
            {"allowed_imports": [FROM_A], "silenced_imports": ["mypackage.* -> mypackage.x._y"]},
            1,
            id="overlapping-counted-as-allowed",
        ),
    ],
)
def test_kept_with_allowed_and_silenced_imports(
    contract_case, options, expected_silenced_import_count
):
    contract, check = _check(contract_case, **options)

    assert check.kept
    assert check.silenced_import_count == expected_silenced_import_count
    assert check.warnings == []
    assert contract.deprecation_warnings == []


@pytest.mark.parametrize(
    "options",
    [
        pytest.param({"allowed_imports": [FROM_A]}, id="allowed"),
        pytest.param({"silenced_imports": [FROM_A]}, id="silenced"),
    ],
)
def test_broken_if_not_all_violations_are_allowed_or_silenced(contract_case, options):
    _, check = _check(contract_case, **options)

    assert not check.kept


def test_deprecated_ignore_imports_are_treated_as_silenced(contract_case):
    contract, check = _check(contract_case, ignore_imports=[FROM_A, FROM_C])

    assert check.kept
    assert check.silenced_import_count == 2
    assert contract.deprecation_warnings == [IGNORE_IMPORTS_DEPRECATION_WARNING]


def test_deprecated_ignore_imports_can_be_combined_with_allowed_imports(contract_case):
    contract, check = _check(contract_case, allowed_imports=[FROM_A], ignore_imports=[FROM_C])

    assert check.kept
    assert check.silenced_import_count == 1
    assert contract.deprecation_warnings == [IGNORE_IMPORTS_DEPRECATION_WARNING]


def test_deprecated_unmatched_ignore_imports_alerting(contract_case):
    contract, check = _check(
        contract_case,
        ignore_imports=[FROM_A, FROM_C, UNMATCHED],
        unmatched_ignore_imports_alerting="warn",
    )

    assert check.kept
    assert check.warnings == [f"No matches for silenced import {UNMATCHED}."]
    assert contract.deprecation_warnings == [
        IGNORE_IMPORTS_DEPRECATION_WARNING,
        ALERTING_DEPRECATION_WARNING,
    ]


@pytest.mark.parametrize(
    "options, expected_errors",
    [
        pytest.param(
            {"ignore_imports": [FROM_A], "silenced_imports": [FROM_C]},
            {
                "ignore_imports": (
                    "'ignore_imports' is deprecated and cannot be used together with "
                    "'silenced_imports'."
                )
            },
            id="ignore_imports-and-silenced_imports",
        ),
        pytest.param(
            {
                "unmatched_ignore_imports_alerting": "warn",
                "unmatched_import_expression_alerting": "warn",
            },
            {
                "unmatched_ignore_imports_alerting": (
                    "'unmatched_ignore_imports_alerting' is deprecated and cannot be used "
                    "together with 'unmatched_import_expression_alerting'."
                )
            },
            id="both-alerting-options",
        ),
        pytest.param(
            {"allowed_imports": [FROM_A, FROM_C], "silenced_imports": [FROM_C]},
            {
                "silenced_imports": (
                    f"Import expressions cannot be both allowed and silenced: '{FROM_C}'."
                )
            },
            id="same-expression-allowed-and-silenced",
        ),
    ],
)
def test_invalid_options(contract_case, options, expected_errors):
    with pytest.raises(InvalidContractOptions) as exc_info:
        _build_contract(contract_case, **options)

    assert exc_info.value.errors == expected_errors


@pytest.mark.parametrize(
    "options, expected_message",
    [
        pytest.param(
            {"allowed_imports": [FROM_A, FROM_C, UNMATCHED]},
            f"No matches for allowed import {UNMATCHED}.",
            id="allowed",
        ),
        pytest.param(
            {"silenced_imports": [FROM_A, FROM_C, UNMATCHED]},
            f"No matches for silenced import {UNMATCHED}.",
            id="silenced",
        ),
    ],
)
class TestUnmatchedImportExpressions:
    def test_errors_by_default(self, contract_case, options, expected_message):
        with pytest.raises(MissingImport, match=expected_message):
            _check(contract_case, **options)

    def test_warns(self, contract_case, options, expected_message):
        _, check = _check(contract_case, unmatched_import_expression_alerting="warn", **options)

        assert check.kept
        assert check.warnings == [expected_message]

    def test_none(self, contract_case, options, expected_message):
        _, check = _check(contract_case, unmatched_import_expression_alerting="none", **options)

        assert check.kept
        assert check.warnings == []
