import pytest
from grimp import ImportGraph

from textwrap import dedent
from importlinter.application.output import console
from importlinter.configuration import settings
from importlinter.contracts.forbidden import ForbiddenContract
from importlinter.domain.contract import ContractCheck
from tests.adapters.timing import FakeTimer


@pytest.fixture(scope="module", autouse=True)
def configure():
    settings.configure(TIMER=FakeTimer())


class TestForbiddenContract:
    @pytest.mark.parametrize("as_packages", (False, True))
    def test_is_kept_when_no_forbidden_modules_imported(self, as_packages: bool):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.blue", "mypackage.yellow"),
            as_packages=as_packages,
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert contract_check.kept

    @pytest.mark.parametrize(
        "as_packages, forbidden_modules, expected_invalid_chains",
        [
            (
                True,
                (
                    "mypackage.blue",
                    "mypackage.green",
                    "mypackage.yellow",
                    "mypackage.purple",
                ),
                [
                    {
                        "upstream_module": "mypackage.green",
                        "downstream_module": "mypackage.one",
                        "chains": [
                            [
                                {
                                    "importer": "mypackage.one.alpha",
                                    "imported": "mypackage.green.beta",
                                    "line_numbers": (3,),
                                }
                            ],
                            [
                                {
                                    "importer": "mypackage.one.alpha.circle",
                                    "imported": "mypackage.green.beta.sphere",
                                    "line_numbers": (8,),
                                },
                            ],
                        ],
                    },
                    {
                        "upstream_module": "mypackage.green",
                        "downstream_module": "mypackage.three",
                        "chains": [
                            [
                                {
                                    "importer": "mypackage.three",
                                    "imported": "mypackage.green",
                                    "line_numbers": (4,),
                                }
                            ]
                        ],
                    },
                    {
                        "upstream_module": "mypackage.purple",
                        "downstream_module": "mypackage.two",
                        "chains": [
                            [
                                {
                                    "importer": "mypackage.two",
                                    "imported": "mypackage.utils",
                                    "line_numbers": (9,),
                                },
                                {
                                    "importer": "mypackage.utils",
                                    "imported": "mypackage.purple",
                                    "line_numbers": (1,),
                                },
                            ]
                        ],
                    },
                ],
            ),
            (
                False,
                (
                    "mypackage.blue",
                    "mypackage.green",
                    "mypackage.yellow",
                    "mypackage.purple",
                ),
                [
                    {
                        "upstream_module": "mypackage.green",
                        "downstream_module": "mypackage.three",
                        "chains": [
                            [
                                {
                                    "importer": "mypackage.three",
                                    "imported": "mypackage.green",
                                    "line_numbers": (4,),
                                }
                            ]
                        ],
                    },
                    {
                        "upstream_module": "mypackage.purple",
                        "downstream_module": "mypackage.two",
                        "chains": [
                            [
                                {
                                    "importer": "mypackage.two",
                                    "imported": "mypackage.utils",
                                    "line_numbers": (9,),
                                },
                                {
                                    "importer": "mypackage.utils",
                                    "imported": "mypackage.purple",
                                    "line_numbers": (1,),
                                },
                            ]
                        ],
                    },
                ],
            ),
        ],
    )
    def test_is_broken_when_forbidden_modules_imported(
        self,
        as_packages: bool,
        forbidden_modules: tuple[str],
        expected_invalid_chains: list[dict],
    ):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=forbidden_modules,
            as_packages=as_packages,
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert not contract_check.kept

        expected_metadata = {"invalid_chains": expected_invalid_chains}

        assert expected_metadata == contract_check.metadata

    @pytest.mark.parametrize(
        "as_packages",
        (False, True),
    )
    def test_is_broken_when_forbidden_external_modules_imported(self, as_packages: bool):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("sqlalchemy", "requests"),
            include_external_packages=True,
            as_packages=as_packages,
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert not contract_check.kept

        expected_metadata = {
            "invalid_chains": [
                {
                    "upstream_module": "sqlalchemy",
                    "downstream_module": "mypackage.three",
                    "chains": [
                        [
                            {
                                "importer": "mypackage.three",
                                "imported": "sqlalchemy",
                                "line_numbers": (1,),
                            }
                        ]
                    ],
                }
            ]
        }

        assert expected_metadata == contract_check.metadata

    @pytest.mark.parametrize("as_packages", (False, True))
    def test_is_invalid_when_forbidden_externals_but_graph_does_not_include_externals(
        self,
        as_packages: bool,
    ):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("sqlalchemy", "requests"),
            as_packages=as_packages,
        )

        with pytest.raises(
            ValueError,
            match=(
                "The top level configuration must have include_external_packages=True "
                "when there are external forbidden modules."
            ),
        ):
            contract.check(graph=graph, verbose=False)

    @pytest.mark.parametrize(
        "as_packages",
        (False, True),
    )
    def test_is_invalid_when_forbidden_module_does_not_exist(self, as_packages: bool):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.blue", "mypackage.nonexistent"),
            as_packages=as_packages,
        )

        with pytest.raises(ValueError, match="Module 'mypackage.nonexistent' does not exist."):
            contract.check(graph=graph, verbose=False)

    def test_is_kept_when_forbidden_external_module_is_not_imported(self):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.blue", "django"),
            include_external_packages=True,
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert contract_check.kept

    @pytest.mark.parametrize(
        "as_packages",
        (False, True),
    )
    def test_ignore_imports_tolerates_duplicates(self, as_packages: bool):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.blue", "mypackage.yellow"),
            ignored_imports=(
                "mypackage.three -> mypackage.green",
                "mypackage.utils -> mypackage.purple",
                "mypackage.three -> mypackage.green",
            ),
            include_external_packages=False,
            as_packages=as_packages,
        )

        check = contract.check(graph=graph, verbose=False)
        assert check.kept

    @pytest.mark.parametrize("as_packages", (False, True))
    def test_allowed_imports_are_allowed_and_not_counted_as_ignored(self, as_packages: bool):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.blue", "mypackage.yellow"),
            allowed_imports=("mypackage.three -> mypackage.green",),
            ignored_imports=("mypackage.utils -> mypackage.purple",),
            as_packages=as_packages,
        )

        check = contract.check(graph=graph, verbose=False)

        assert check.kept
        assert check.ignored_import_count == 1

    def test_import_that_is_both_allowed_and_ignored_is_counted_as_ignored(self):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.blue", "mypackage.yellow"),
            allowed_imports=("mypackage.three -> mypackage.green",),
            ignored_imports=("mypackage.three -> mypackage.green",),
        )

        check = contract.check(graph=graph, verbose=False)

        assert check.kept
        assert check.ignored_import_count == 1

    @pytest.mark.parametrize("alerting", ("none", "warn", "error"))
    def test_unmatched_allowed_imports_are_not_reported(self, alerting: str):
        graph = self._build_graph()
        contract = ForbiddenContract(
            name="Forbid contract",
            session_options={
                "root_packages": ["mypackage"],
                "include_external_packages": False,
                "exclude_type_checking_imports": False,
                "contract_types": [],
            },
            contract_options={
                "source_modules": ("mypackage.one",),
                "forbidden_modules": "mypackage.purple",
                "allowed_imports": ["mypackage.one -> mypackage.nonexistent"],
                "unmatched_ignored_imports_alerting": alerting,
            },
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert contract_check.warnings == []

    def test_verbose_output_lists_match_counts_for_allowed_and_ignored_imports(self, capsys):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.blue", "mypackage.yellow"),
            allowed_imports=(
                "mypackage.three -> mypackage.green",
                "mypackage.three -> mypackage.nonexistent",
            ),
            ignored_imports=("mypackage.utils -> mypackage.purple",),
        )

        contract.check(graph=graph, verbose=True)

        output = capsys.readouterr().out
        assert "Allowed imports:" in output
        assert "mypackage.three -> mypackage.green (1 matching import)" in output
        assert "mypackage.three -> mypackage.nonexistent (0 matching imports)" in output
        assert "Ignored imports:" in output
        assert "mypackage.utils -> mypackage.purple (1 matching import)" in output

    def test_verbose_match_counts_for_allowed_and_ignored_imports_are_independent(self, capsys):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.blue", "mypackage.yellow"),
            allowed_imports=("mypackage.three -> mypackage.green",),
            ignored_imports=("mypackage.three -> mypackage.green",),
        )

        contract.check(graph=graph, verbose=True)

        output = capsys.readouterr().out
        assert output.count("mypackage.three -> mypackage.green (1 matching import)") == 2

    def test_non_verbose_output_does_not_list_imports(self, capsys):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.blue", "mypackage.yellow"),
            allowed_imports=("mypackage.three -> mypackage.green",),
        )

        contract.check(graph=graph, verbose=False)

        assert "Allowed imports" not in capsys.readouterr().out

    def test_wildcards_in_source_modules_are_resolved(self):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.green"),
            source_modules=("mypackage.one.*",),
            include_external_packages=False,
        )

        check = contract.check(graph=graph, verbose=False)
        assert check.metadata == {
            "invalid_chains": [
                {
                    "upstream_module": "mypackage.green",
                    "downstream_module": "mypackage.one.alpha",
                    "chains": [
                        [
                            {
                                "importer": "mypackage.one.alpha",
                                "imported": "mypackage.green.beta",
                                "line_numbers": (3,),
                            },
                        ],
                        [
                            {
                                "importer": "mypackage.one.alpha.circle",
                                "imported": "mypackage.green.beta.sphere",
                                "line_numbers": (8,),
                            },
                        ],
                    ],
                },
            ],
        }

    def test_recursive_wildcards_in_source_modules_are_resolved(self):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.green"),
            source_modules=("mypackage.one.**",),
            include_external_packages=False,
        )

        check = contract.check(graph=graph, verbose=False)
        assert check.metadata == {
            "invalid_chains": [
                {
                    "upstream_module": "mypackage.green",
                    "downstream_module": "mypackage.one.alpha",
                    "chains": [
                        [
                            {
                                "importer": "mypackage.one.alpha",
                                "imported": "mypackage.green.beta",
                                "line_numbers": (3,),
                            },
                        ],
                        [
                            {
                                "importer": "mypackage.one.alpha.circle",
                                "imported": "mypackage.green.beta.sphere",
                                "line_numbers": (8,),
                            },
                        ],
                    ],
                },
                {
                    "upstream_module": "mypackage.green",
                    "downstream_module": "mypackage.one.alpha.circle",
                    "chains": [
                        [
                            {
                                "importer": "mypackage.one.alpha.circle",
                                "imported": "mypackage.green.beta.sphere",
                                "line_numbers": (8,),
                            },
                        ],
                    ],
                },
            ],
        }

    def test_wildcards_in_forbidden_modules_are_resolved(self):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.green.*"),
            source_modules=("mypackage.one",),
            include_external_packages=False,
        )

        check = contract.check(graph=graph, verbose=False)
        assert check.metadata == {
            "invalid_chains": [
                {
                    "upstream_module": "mypackage.green.beta",
                    "downstream_module": "mypackage.one",
                    "chains": [
                        [
                            {
                                "importer": "mypackage.one.alpha",
                                "imported": "mypackage.green.beta",
                                "line_numbers": (3,),
                            },
                        ],
                        [
                            {
                                "importer": "mypackage.one.alpha.circle",
                                "imported": "mypackage.green.beta.sphere",
                                "line_numbers": (8,),
                            },
                        ],
                    ],
                },
            ],
        }

    def test_recursive_wildcards_in_forbidden_modules_are_resolved(self):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.green.**"),
            source_modules=("mypackage.one",),
            include_external_packages=False,
        )

        check = contract.check(graph=graph, verbose=False)
        assert check.metadata == {
            "invalid_chains": [
                {
                    "upstream_module": "mypackage.green.beta",
                    "downstream_module": "mypackage.one",
                    "chains": [
                        [
                            {
                                "importer": "mypackage.one.alpha",
                                "imported": "mypackage.green.beta",
                                "line_numbers": (3,),
                            },
                        ],
                        [
                            {
                                "importer": "mypackage.one.alpha.circle",
                                "imported": "mypackage.green.beta.sphere",
                                "line_numbers": (8,),
                            },
                        ],
                    ],
                },
                {
                    "upstream_module": "mypackage.green.beta.sphere",
                    "downstream_module": "mypackage.one",
                    "chains": [
                        [
                            {
                                "importer": "mypackage.one.alpha.circle",
                                "imported": "mypackage.green.beta.sphere",
                                "line_numbers": (8,),
                            },
                        ],
                    ],
                },
            ],
        }

    @pytest.mark.parametrize("as_packages", (False, True))
    def test_source_module_equal_to_forbidden_module_is_skipped(self, as_packages: bool):
        graph = self._build_graph()
        contract = self._build_contract(
            source_modules=("mypackage.one",),
            forbidden_modules=("mypackage.one",),
            as_packages=as_packages,
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert contract_check.kept

    def test_wildcard_forbidding_source_module_skips_self_and_keeps_unrelated_source(self):
        graph = self._build_graph()
        contract = self._build_contract(
            source_modules=("mypackage.blue",),
            forbidden_modules=("mypackage.*",),
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert contract_check.kept

    def test_wildcard_forbidding_source_module_still_detects_sibling_imports(self):
        graph = self._build_graph()
        contract = self._build_contract(
            source_modules=("mypackage.one",),
            forbidden_modules=("mypackage.*",),
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert not contract_check.kept
        forbidden = {
            chain["upstream_module"] for chain in contract_check.metadata["invalid_chains"]
        }
        assert "mypackage.green" in forbidden
        assert "mypackage.one" not in forbidden

    @pytest.mark.parametrize(
        "source_module, forbidden_module",
        [
            ("mypackage.one", "mypackage.one.alpha"),
            ("mypackage.one.alpha", "mypackage.one"),
        ],
    )
    def test_imports_within_overlapping_packages_are_allowed(
        self, source_module: str, forbidden_module: str
    ):
        graph = self._build_graph()
        contract = self._build_contract(
            source_modules=(source_module,),
            forbidden_modules=(forbidden_module,),
            as_packages=True,
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert contract_check.kept

    def test_overlapping_modules_not_treated_as_packages_are_still_checked(self):
        graph = ImportGraph()
        for module in ("mypackage", "mypackage.one", "mypackage.one.alpha"):
            graph.add_module(module)
        graph.add_import(
            importer="mypackage.one",
            imported="mypackage.one.alpha",
            line_number=1,
            line_contents="from . import alpha",
        )
        contract = self._build_contract(
            source_modules=("mypackage.one",),
            forbidden_modules=("mypackage.one.alpha",),
            as_packages=False,
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert not contract_check.kept

    @pytest.mark.parametrize("verbose", (False, True))
    @pytest.mark.parametrize(
        "source_modules, forbidden_modules, ignored_imports, allow_indirect_imports, "
        "expected_violations",
        [
            pytest.param(
                ("mypackage",),
                ("mypackage.catalog",),
                ("** -> mypackage.catalog.api",),
                True,
                {("mypackage", "mypackage.catalog"): {"mypackage.other"}},
                id="forbidden-inside-source",
            ),
            pytest.param(
                ("mypackage",),
                ("mypackage.catalog",),
                ("** -> mypackage.catalog.api",),
                False,
                # billing.invoices -> other -> catalog.internal is not reported, as it contains the
                # shorter chain other -> catalog.internal.
                {("mypackage", "mypackage.catalog"): {"mypackage.other"}},
                id="forbidden-inside-source-indirect",
            ),
            pytest.param(
                ("**",),
                ("mypackage.catalog",),
                ("** -> mypackage.catalog.api",),
                True,
                # mypackage.catalog.api is a source module, so can't import the rest of the catalog.
                {
                    ("mypackage", "mypackage.catalog"): {"mypackage.other"},
                    ("mypackage.other", "mypackage.catalog"): {"mypackage.other"},
                    ("mypackage.catalog.api", "mypackage.catalog"): {"mypackage.catalog.api"},
                },
                id="forbidden-inside-wildcard-source",
            ),
            pytest.param(
                ("mypackage.billing",),
                ("mypackage",),
                ("** -> mypackage.utils",),
                True,
                {("mypackage.billing", "mypackage"): {"mypackage.billing.invoices"}},
                id="source-inside-forbidden",
            ),
            pytest.param(
                ("mypackage.billing",),
                ("mypackage",),
                ("** -> mypackage.utils",),
                False,
                {("mypackage.billing", "mypackage"): {"mypackage.billing.invoices"}},
                id="source-inside-forbidden-indirect",
            ),
            pytest.param(
                ("mypackage.billing",),
                ("**",),
                ("** -> mypackage.utils",),
                True,
                # mypackage.billing.invoices is a forbidden module, so billing can't import it.
                {
                    ("mypackage.billing", "mypackage"): {"mypackage.billing.invoices"},
                    ("mypackage.billing", "mypackage.billing.invoices"): {"mypackage.billing"},
                    ("mypackage.billing", "mypackage.other"): {"mypackage.billing.invoices"},
                },
                id="source-inside-wildcard-forbidden",
            ),
        ],
    )
    def test_imports_outside_overlap_are_checked(
        self,
        source_modules,
        forbidden_modules,
        ignored_imports,
        expected_violations,
        allow_indirect_imports,
        verbose,
    ):
        """
        Overlapping source and forbidden modules still forbid imports, other than those within
        the overlap. See https://github.com/import-linter/import-linter/issues/423.
        """
        graph = ImportGraph()
        for module in (
            "mypackage",
            "mypackage.billing",
            "mypackage.billing.invoices",
            "mypackage.catalog",
            "mypackage.catalog.api",
            "mypackage.catalog.internal",
            "mypackage.other",
            "mypackage.utils",
        ):
            graph.add_module(module)
        for importer, imported in (
            # Violations.
            ("mypackage.other", "mypackage.catalog.internal"),
            ("mypackage.billing.invoices", "mypackage.other"),
            # Imports within an overlap, or ignored.
            ("mypackage.catalog.api", "mypackage.catalog.internal"),
            ("mypackage.billing", "mypackage.billing.invoices"),
            ("mypackage.billing.invoices", "mypackage.utils"),
            ("mypackage.other", "mypackage.catalog.api"),
        ):
            graph.add_import(
                importer=importer, imported=imported, line_number=1, line_contents="-"
            )
        contract = self._build_contract(
            source_modules=source_modules,
            forbidden_modules=forbidden_modules,
            ignored_imports=ignored_imports,
            allow_indirect_imports=allow_indirect_imports,
        )

        contract_check = contract.check(graph=graph, verbose=verbose)

        assert not contract_check.kept
        # Just check where the illegal chains start, as chains vary with allow_indirect_imports.
        assert {
            (data["downstream_module"], data["upstream_module"]): {
                chain[0]["importer"] for chain in data["chains"]
            }
            for data in contract_check.metadata["invalid_chains"]
        } == expected_violations

    @pytest.mark.parametrize(
        "as_packages, forbidden_modules, expected_invalid_chains",
        [
            (
                True,
                ("mypackage.green",),
                [
                    {
                        "upstream_module": "mypackage.green",
                        "downstream_module": "mypackage.one",
                        "chains": [
                            [
                                {
                                    "importer": "mypackage.one.alpha.circle",
                                    "imported": "mypackage.green.beta.sphere",
                                    "line_numbers": (8,),
                                },
                            ]
                        ],
                    },
                    {
                        "upstream_module": "mypackage.green",
                        "downstream_module": "mypackage.three",
                        "chains": [
                            [
                                {
                                    "importer": "mypackage.three",
                                    "imported": "mypackage.green",
                                    "line_numbers": (4,),
                                },
                            ]
                        ],
                    },
                ],
            ),
            (
                False,
                ("mypackage.green",),
                [
                    {
                        "upstream_module": "mypackage.green",
                        "downstream_module": "mypackage.three",
                        "chains": [
                            [
                                {
                                    "importer": "mypackage.three",
                                    "imported": "mypackage.green",
                                    "line_numbers": (4,),
                                },
                            ]
                        ],
                    },
                ],
            ),
        ],
    )
    def test_ignore_imports_with_wildcards(
        self,
        as_packages: bool,
        forbidden_modules: tuple[str],
        expected_invalid_chains: list[dict],
    ):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=forbidden_modules,
            ignored_imports=("mypackage.*.alpha -> mypackage.*.beta",),
            as_packages=as_packages,
        )

        check = contract.check(graph=graph, verbose=False)
        assert check.metadata == {
            "invalid_chains": expected_invalid_chains,
        }

    @pytest.mark.parametrize("as_packages", (False, True))
    def test_ignore_imports_with_recursive_wildcards(self, as_packages: bool):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.green",),
            ignored_imports=(
                "mypackage.**.alpha -> mypackage.**.beta",
                "mypackage.**.circle -> mypackage.**.sphere",
            ),
            as_packages=as_packages,
        )

        check = contract.check(graph=graph, verbose=False)
        assert check.metadata == {
            "invalid_chains": [
                {
                    "upstream_module": "mypackage.green",
                    "downstream_module": "mypackage.three",
                    "chains": [
                        [
                            {
                                "importer": "mypackage.three",
                                "imported": "mypackage.green",
                                "line_numbers": (4,),
                            }
                        ]
                    ],
                },
            ]
        }

    @pytest.mark.parametrize(
        "importer",
        ("mypackage.one", "mypackage.one.alpha"),
    )
    @pytest.mark.parametrize(
        "imported",
        ("mypackage.mauve", "mypackage.mauve.beta"),
    )
    @pytest.mark.parametrize(
        "allow_indirect_imports",
        (False, True),
    )
    def test_allow_indirect_imports(self, importer, imported, allow_indirect_imports):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.mauve",),
            allow_indirect_imports=allow_indirect_imports,
        )
        graph.add_module("mypackage.mauve")
        # Add a direct import.
        graph.add_import(
            importer=importer,
            imported=imported,
            line_number=10,
            line_contents="-",
        )
        # Add an indirect import.
        graph.add_import(
            importer="mypackage.one.delta",
            imported="mypackage.something",
            line_number=20,
            line_contents="-",
        )
        graph.add_import(
            importer="mypackage.something",
            imported="mypackage.mauve.gamma",
            line_number=30,
            line_contents="-",
        )

        contract_check = contract.check(graph=graph, verbose=False)

        direct_chain = [
            {
                "importer": importer,
                "imported": imported,
                "line_numbers": (10,),
            },
        ]
        indirect_chain = [
            {
                "importer": "mypackage.one.delta",
                "imported": "mypackage.something",
                "line_numbers": (20,),
            },
            {
                "importer": "mypackage.something",
                "imported": "mypackage.mauve.gamma",
                "line_numbers": (30,),
            },
        ]
        if allow_indirect_imports:
            expected_chains = [direct_chain]
        else:
            expected_chains = [direct_chain, indirect_chain]
        assert contract_check.metadata == {
            "invalid_chains": [
                {
                    "upstream_module": "mypackage.mauve",
                    "downstream_module": "mypackage.one",
                    "chains": expected_chains,
                },
            ],
        }

    @pytest.mark.parametrize(
        "as_packages_string",
        ("False", "True"),
    )
    def test_ignore_imports_adds_warnings(self, as_packages_string: str):
        graph = self._build_graph()
        contract = ForbiddenContract(
            name="Forbid contract",
            session_options={
                "root_packages": ["mypackage"],
                "include_external_packages": False,
                "exclude_type_checking_imports": False,
                "contract_types": [],
            },
            contract_options={
                "source_modules": ("mypackage.one", "mypackage.two", "mypackage.three"),
                "forbidden_modules": "mypackage.purple",
                "ignored_imports": [
                    "mypackage.one -> mypackage.two.nonexistent",
                    "mypackage.*.nonexistent -> mypackage.three",
                ],
                "unmatched_ignored_imports_alerting": "warn",
                "as_packages": as_packages_string,
            },
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert set(contract_check.warnings) == {
            "No matches for ignored import mypackage.one -> mypackage.two.nonexistent.",
            "No matches for ignored import mypackage.*.nonexistent -> mypackage.three.",
        }

    @pytest.mark.parametrize(
        "as_packages",
        (False, True),
    )
    @pytest.mark.parametrize(
        "module, expected_error",
        (
            (
                "requests.something",
                (
                    "Invalid forbidden module requests.something: "
                    "subpackages of external packages are not valid."
                ),
            ),
            # N.B. google.protobuf is a namespace package, but unless it is specified
            # as a root package, it will just appear in the graph as an external package
            # named 'google', so won't be treated any differently to other packages.
            (
                "google.protobuf",
                (
                    "Invalid forbidden module google.protobuf: "
                    "subpackages of external packages are not valid."
                ),
            ),
        ),
    )
    def test_is_invalid_when_subpackages_of_external_packages_are_provided(
        self,
        module: str,
        expected_error: str,
        as_packages: bool,
    ):
        graph = self._build_graph()
        contract = self._build_contract(
            forbidden_modules=("mypackage.blue", module),
            include_external_packages=True,
            as_packages=as_packages,
        )

        with pytest.raises(
            ValueError,
            match=expected_error,
        ):
            contract.check(graph=graph, verbose=False)

    def _build_graph(self):
        graph = ImportGraph()
        for module in (
            "one",
            "one.alpha",
            "one.alpha.circle",
            "two",
            "three",
            "blue",
            "green",
            "green.beta",
            "green.beta.sphere",
            "yellow",
            "purple",
            "utils",
        ):
            graph.add_module(f"mypackage.{module}")
        for external_module in ("sqlalchemy", "requests", "google"):
            graph.add_module(external_module, is_squashed=True)
        graph.add_import(
            importer="mypackage.one.alpha",
            imported="mypackage.green.beta",
            line_number=3,
            line_contents="foo",
        )
        graph.add_import(
            importer="mypackage.one.alpha.circle",
            imported="mypackage.green.beta.sphere",
            line_number=8,
            line_contents="foo",
        )
        graph.add_import(
            importer="mypackage.three",
            imported="mypackage.green",
            line_number=4,
            line_contents="foo",
        )
        graph.add_import(
            importer="mypackage.two",
            imported="mypackage.utils",
            line_number=9,
            line_contents="foo",
        )
        graph.add_import(
            importer="mypackage.utils",
            imported="mypackage.purple",
            line_number=1,
            line_contents="foo",
        )
        graph.add_import(
            importer="mypackage.three",
            imported="sqlalchemy",
            line_number=1,
            line_contents="foo",
        )
        return graph

    def _build_contract(
        self,
        forbidden_modules,
        ignored_imports=None,
        allowed_imports=None,
        include_external_packages=False,
        allow_indirect_imports=None,
        source_modules=None,
        as_packages=True,
    ):
        session_options = {"root_packages": ["mypackage"]}
        if include_external_packages:
            session_options["include_external_packages"] = True

        contract_options = {
            "source_modules": source_modules
            or ("mypackage.one", "mypackage.two", "mypackage.three"),
            "forbidden_modules": forbidden_modules,
            "ignored_imports": ignored_imports or [],
        }
        if allowed_imports is not None:
            contract_options["allowed_imports"] = allowed_imports

        if allow_indirect_imports is not None:
            contract_options["allow_indirect_imports"] = (
                "true" if allow_indirect_imports else "false"
            )
        contract_options["as_packages"] = "true" if as_packages else "false"

        return ForbiddenContract(
            name="Forbid contract",
            session_options=session_options,
            contract_options=contract_options,
        )


class TestForbiddenContractQueryDirection:
    """
    The quick check for connected pairs queries from whichever side has fewer modules. These
    tests make sure both directions find the same chains, and that they match the verbose
    mode, which skips the quick check and searches every pair.
    """

    # Each shape adds a decoy module that isn't involved in any chains, so that the same pairs
    # are searched from the source side in one shape and from the forbidden side in the other.
    MORE_FORBIDDEN_MODULES = (
        ("mypackage.source_a", "mypackage.source_b"),
        ("mypackage.forbidden_x", "mypackage.forbidden_y", "mypackage.decoy_forbidden"),
    )
    MORE_SOURCE_MODULES = (
        ("mypackage.source_a", "mypackage.source_b", "mypackage.decoy_source"),
        ("mypackage.forbidden_x", "mypackage.forbidden_y"),
    )

    @pytest.mark.parametrize(
        "as_packages, allow_indirect_imports, expected_pairs",
        [
            (
                True,
                True,
                [
                    ("mypackage.source_a", "mypackage.forbidden_x"),
                    ("mypackage.source_a", "mypackage.forbidden_y"),
                ],
            ),
            (
                True,
                False,
                [
                    ("mypackage.source_a", "mypackage.forbidden_x"),
                    ("mypackage.source_b", "mypackage.forbidden_x"),
                    ("mypackage.source_a", "mypackage.forbidden_y"),
                ],
            ),
            (
                False,
                True,
                [
                    ("mypackage.source_a", "mypackage.forbidden_y"),
                ],
            ),
            (
                False,
                False,
                [
                    ("mypackage.source_b", "mypackage.forbidden_x"),
                    ("mypackage.source_a", "mypackage.forbidden_y"),
                ],
            ),
        ],
    )
    def test_both_query_directions_find_the_same_chains(
        self,
        as_packages: bool,
        allow_indirect_imports: bool,
        expected_pairs: list[tuple[str, str]],
    ):
        results = []
        for source_modules, forbidden_modules in (
            self.MORE_FORBIDDEN_MODULES,
            self.MORE_SOURCE_MODULES,
        ):
            for verbose in (False, True):
                contract = ForbiddenContract(
                    name="Forbid contract",
                    session_options={
                        "root_packages": ["mypackage"],
                        "include_external_packages": False,
                        "exclude_type_checking_imports": False,
                        "contract_types": [],
                    },
                    contract_options={
                        "source_modules": source_modules,
                        "forbidden_modules": forbidden_modules,
                        "as_packages": "true" if as_packages else "false",
                        "allow_indirect_imports": "true" if allow_indirect_imports else "false",
                    },
                )
                results.append(contract.check(graph=self._build_graph(), verbose=verbose))

        first_result = results[0]
        assert [
            (chain["downstream_module"], chain["upstream_module"])
            for chain in first_result.metadata["invalid_chains"]
        ] == expected_pairs
        for result in results[1:]:
            assert result.kept is False
            assert result.metadata == first_result.metadata

    def _build_graph(self) -> ImportGraph:
        graph = ImportGraph()
        for module in (
            "source_a",
            "source_a.child",
            "source_b",
            "source_b.child",
            "forbidden_x",
            "forbidden_x.child",
            "forbidden_y",
            "middle",
            "decoy_source",
            "decoy_forbidden",
        ):
            graph.add_module(f"mypackage.{module}")
        for importer, imported in (
            # Only an import when treating modules as packages.
            ("source_a.child", "forbidden_x.child"),
            # Direct import.
            ("source_a", "forbidden_y"),
            # Indirect import.
            ("source_b", "middle"),
            ("middle", "forbidden_x"),
            # Indirect import from a descendant, using the same route as above.
            ("source_b.child", "middle"),
            # The decoys are never source and forbidden modules in the same contract.
            ("decoy_source", "decoy_forbidden"),
        ):
            graph.add_import(
                importer=f"mypackage.{importer}",
                imported=f"mypackage.{imported}",
                line_number=1,
                line_contents="-",
            )
        return graph


class TestForbiddenContractForNamespacePackages:
    @pytest.mark.parametrize(
        "forbidden, is_kept",
        [
            ("namespace.subnamespace.portiontwo.green", False),
            ("namespace.subnamespace.portiontwo.blue", True),
        ],
    )
    def test_allows_forbidding_of_inter_portion_imports(self, forbidden, is_kept):
        graph = ImportGraph()
        for module in (
            "portionone",
            "portionone.blue",
            "subnamespace.portiontwo",
            "subnamespace.portiontwo.green",
            "subnamespace.portiontwo.blue",
        ):
            graph.add_module(f"namespace.{module}")
        for external_module in ("sqlalchemy", "requests"):
            graph.add_module(external_module, is_squashed=True)
        # Add import from one portion to another.
        graph.add_import(
            importer="namespace.portionone.blue",
            imported="namespace.subnamespace.portiontwo.green",
            line_number=3,
            line_contents="-",
        )
        contract = self._build_contract(
            root_packages=["namespace.portionone", "namespace.subnamespace.portiontwo"],
            source_modules=("namespace.portionone.blue",),
            forbidden_modules=(forbidden,),
        )

        contract_check = contract.check(graph=graph, verbose=False)

        assert contract_check.kept == is_kept

    def _build_contract(
        self,
        root_packages,
        source_modules,
        forbidden_modules,
        include_external_packages=False,
    ):
        session_options = {"root_packages": root_packages}
        if include_external_packages:
            session_options["include_external_packages"] = True

        return ForbiddenContract(
            name="Forbid contract",
            session_options=session_options,
            contract_options={
                "source_modules": source_modules,
                "forbidden_modules": forbidden_modules,
            },
        )


def test_render_broken_contract():
    contract = ForbiddenContract(
        name="Forbid contract",
        session_options={
            "root_packages": ["mypackage"],
            "include_external_packages": False,
            "exclude_type_checking_imports": False,
            "contract_types": [],
        },
        contract_options={
            "source_modules": ("mypackage.one", "mypackage.two", "mypackage.three"),
            "forbidden_modules": (
                "mypackage.blue",
                "mypackage.green",
                "mypackage.yellow",
                "mypackage.purple",
            ),
        },
    )
    check = ContractCheck(
        kept=False,
        metadata={
            "invalid_chains": [
                {
                    "upstream_module": "mypackage.purple",
                    "downstream_module": "mypackage.two",
                    "chains": [
                        [
                            {
                                "importer": "mypackage.two",
                                "imported": "mypackage.utils",
                                "line_numbers": (9,),
                            },
                            {
                                "importer": "mypackage.utils",
                                "imported": "mypackage.purple",
                                "line_numbers": (1,),
                            },
                        ]
                    ],
                },
                {
                    "upstream_module": "mypackage.green",
                    "downstream_module": "mypackage.three",
                    "chains": [
                        [
                            {
                                "importer": "mypackage.three",
                                "imported": "mypackage.green",
                                "line_numbers": (4,),
                            }
                        ]
                    ],
                },
            ]
        },
    )

    with console.capture() as capture:
        contract.render_broken_contract(check)

    assert capture.get() == dedent(
        """\
        mypackage.two is not allowed to import mypackage.purple:

        -   mypackage.two -> mypackage.utils (l.9)
            mypackage.utils -> mypackage.purple (l.1)


        mypackage.three is not allowed to import mypackage.green:

        -   mypackage.three -> mypackage.green (l.4)


        """
    )


@pytest.mark.parametrize(
    "broken_contract_guidance, expected_broken_contract_guidance_output",
    (
        (
            "Use the mypackage.blue interface.\nMore info: http://docs/blue",
            "Use the mypackage.blue interface.\nMore info: http://docs/blue\n\n",
        ),
        # A single line, as supplied by a single-line INI value.
        (
            "Use the mypackage.blue interface.",
            "Use the mypackage.blue interface.\n\n",
        ),
        # Unconfigured and empty guidance should both render nothing.
        (None, ""),
        ("", ""),
    ),
)
def test_render_broken_contract_guidance(
    broken_contract_guidance, expected_broken_contract_guidance_output
):
    contract_options = {
        "source_modules": ("mypackage.one",),
        "forbidden_modules": ("mypackage.blue",),
    }
    if broken_contract_guidance is not None:
        contract_options["broken_contract_guidance"] = broken_contract_guidance

    contract = ForbiddenContract(
        name="Forbid contract",
        session_options={
            "root_packages": ["mypackage"],
            "include_external_packages": False,
            "exclude_type_checking_imports": False,
            "contract_types": [],
        },
        contract_options=contract_options,
    )
    check = ContractCheck(
        kept=False,
        metadata={
            "invalid_chains": [
                {
                    "upstream_module": "mypackage.blue",
                    "downstream_module": "mypackage.one",
                    "chains": [
                        [
                            {
                                "importer": "mypackage.one",
                                "imported": "mypackage.blue",
                                "line_numbers": (3,),
                            }
                        ]
                    ],
                },
            ]
        },
    )

    with console.capture() as capture:
        contract.render_broken_contract(check)

    assert (
        capture.get()
        == dedent(
            """\
        mypackage.one is not allowed to import mypackage.blue:

        -   mypackage.one -> mypackage.blue (l.3)


        """
        )
        + expected_broken_contract_guidance_output
    )


class TestVerbosePrint:
    def test_verbose(self):
        timer = FakeTimer()
        timer.setup(tick_duration=10, increment=0)
        settings.configure(TIMER=timer)

        graph = ImportGraph()
        for module in (
            "one",
            "one.alpha",
            "two",
            "three",
            "blue",
            "green",
            "green.beta",
            "yellow",
            "purple",
            "utils",
        ):
            graph.add_module(f"mypackage.{module}")
        graph.add_import(
            importer="mypackage.one.alpha",
            imported="mypackage.green.beta",
            line_number=3,
            line_contents="foo",
        )
        graph.add_import(
            importer="mypackage.three",
            imported="mypackage.green",
            line_number=4,
            line_contents="foo",
        )
        graph.add_import(
            importer="mypackage.two",
            imported="mypackage.utils",
            line_number=9,
            line_contents="foo",
        )
        graph.add_import(
            importer="mypackage.utils",
            imported="mypackage.purple",
            line_number=1,
            line_contents="foo",
        )
        graph.add_import(
            importer="mypackage.three",
            imported="sqlalchemy",
            line_number=1,
            line_contents="foo",
        )
        contract = ForbiddenContract(
            name="Forbid contract",
            session_options={
                "root_packages": ["mypackage"],
                "include_external_packages": False,
                "exclude_type_checking_imports": False,
                "contract_types": [],
            },
            contract_options={
                "source_modules": ("mypackage.one", "mypackage.two", "mypackage.three"),
                "forbidden_modules": (
                    "mypackage.blue",
                    "mypackage.green",
                    "mypackage.yellow",
                    "mypackage.purple",
                ),
                "ignored_imports": [],
                "allow_indirect_imports": "false",
            },
        )

        with console.capture() as capture:
            contract.check(graph=graph, verbose=True)

        assert capture.get() == dedent(
            """\
            Searching for import chains from mypackage.one to mypackage.blue...
            Found 0 illegal chains in 10s.
            Searching for import chains from mypackage.one to mypackage.green...
            Found 1 illegal chain in 10s.
            Searching for import chains from mypackage.one to mypackage.purple...
            Found 0 illegal chains in 10s.
            Searching for import chains from mypackage.one to mypackage.yellow...
            Found 0 illegal chains in 10s.
            Searching for import chains from mypackage.three to mypackage.blue...
            Found 0 illegal chains in 10s.
            Searching for import chains from mypackage.three to mypackage.green...
            Found 1 illegal chain in 10s.
            Searching for import chains from mypackage.three to mypackage.purple...
            Found 0 illegal chains in 10s.
            Searching for import chains from mypackage.three to mypackage.yellow...
            Found 0 illegal chains in 10s.
            Searching for import chains from mypackage.two to mypackage.blue...
            Found 0 illegal chains in 10s.
            Searching for import chains from mypackage.two to mypackage.green...
            Found 0 illegal chains in 10s.
            Searching for import chains from mypackage.two to mypackage.purple...
            Found 1 illegal chain in 10s.
            Searching for import chains from mypackage.two to mypackage.yellow...
            Found 0 illegal chains in 10s.
            """
        )
