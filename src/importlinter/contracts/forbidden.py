from __future__ import annotations

import itertools
from typing import Any
from collections.abc import Iterable, Iterator

from grimp import ImportGraph

from importlinter.application import contract_utils, output, rendering
from importlinter.application.contract_utils import AlertLevel
from importlinter.configuration import settings
from importlinter.domain import fields
from importlinter.domain.contract import Contract, ContractCheck
from importlinter.domain.helpers import module_expressions_to_modules
from importlinter.domain.imports import ImportExpression, Module

from ._common import format_line_numbers


class ForbiddenContract(Contract):
    """
    Forbidden contracts check that one set of modules are not imported by another set of modules.
    Indirect imports will also be checked.

    Each source module is checked against each forbidden module separately. Where they overlap (the
    same module, or, when treated as packages, one contains the other), imports within the overlap
    are allowed. For example, a source module ``mypackage`` may not import a forbidden module
    ``mypackage.foo`` from outside ``mypackage.foo``, but ``mypackage.foo`` may import itself. See
    the documentation for details.

    Configuration options:
        - source_modules:    A set of Modules that should not import the forbidden modules.
        - forbidden_modules: A set of Modules that should not be imported by the source modules.
        - allowed_imports:   A set of ImportExpressions. These imports are part of the intended
                             design, so are allowed even though they would otherwise break the
                             contract. Expressions that don't match any imports are not reported.
                             (Optional.)
        - ignored_imports:   A set of ImportExpressions. These imports will be ignored if the import
                             would cause a contract to be broken, adding it to the set will cause
                             the contract be kept instead. Unlike allowed imports, they are counted
                             in the output as ignored imports. (Optional.)
        - allow_indirect_imports:  Whether to allow indirect imports to forbidden modules.
                             "True" or "true" will be treated as True. (Optional.)
        - unmatched_ignored_imports_alerting: Decides how to report when the expression in the
                             `ignored_imports` set is not found in the graph. Valid
                             values are "none", "warn", "error". Default value is "error". This does
                             not apply to `allowed_imports`: it's fine for those not to match.
        - as_packages:       Whether to treat the source and forbidden modules as packages. If
                             False, each of the modules passed in will be treated as a module
                             rather than a package. Default behaviour is True (treat modules as
                             packages).
        - broken_contract_guidance:      Guidance explaining how to fix the contract if it's
                             broken. These are displayed after the contract's violations.
                             (Optional.)
    """

    type_name = "forbidden"

    source_modules = fields.SetField(subfield=fields.ModuleExpressionField())
    forbidden_modules = fields.SetField(subfield=fields.ModuleExpressionField())
    allowed_imports = fields.SetField(subfield=fields.ImportExpressionField(), required=False)
    ignored_imports = fields.SetField(subfield=fields.ImportExpressionField(), required=False)
    allow_indirect_imports = fields.BooleanField(required=False, default=False)
    unmatched_ignored_imports_alerting = fields.EnumField(AlertLevel, default=AlertLevel.ERROR)
    as_packages = fields.BooleanField(required=False, default=True)
    broken_contract_guidance = fields.TextField(required=False)

    def check(self, graph: ImportGraph, verbose: bool, **kwargs: Any) -> ContractCheck:
        is_kept = True
        invalid_chains = []

        import_removal = contract_utils.remove_allowed_and_ignored_imports(
            graph=graph,
            allowed_imports=self.allowed_imports,  # type: ignore
            ignored_imports=self.ignored_imports,  # type: ignore
            unmatched_alerting=self.unmatched_ignored_imports_alerting,  # type: ignore
        )
        self._print_match_counts("Allowed imports", import_removal.allowed_match_counts, verbose)
        self._print_match_counts("Ignored imports", import_removal.ignored_match_counts, verbose)

        source_modules = list(
            module_expressions_to_modules(
                graph,
                self.source_modules,  # type: ignore
            )
        )
        forbidden_modules = list(
            module_expressions_to_modules(
                graph,
                self.forbidden_modules,  # type: ignore
            )
        )

        internal_forbidden, external_forbidden = (
            self._partition_modules_by_whether_they_are_internal(forbidden_modules)
        )

        self._check_all_modules_exist_in_graph(source_modules, graph)
        # Internal modules are always in the graph, so a missing one is a mistake.
        self._check_all_modules_exist_in_graph(internal_forbidden, graph)

        self._validate_external_forbidden_modules(external_forbidden)

        # We only need to check for illegal imports for forbidden modules that are in the graph.
        forbidden_modules_in_graph = [m for m in forbidden_modules if m.name in graph.modules]

        as_packages: bool = self.as_packages  # type: ignore

        # Each pair is checked as if it were a separate contract.
        for source_module, forbidden_module in self._find_modules_to_visit(
            source_modules, forbidden_modules_in_graph, graph, verbose
        ):
            if source_module == forbidden_module:
                output.verbose_print(
                    verbose,
                    f"Skipping {source_module}, as it is both a source and forbidden module.",
                )
                continue
            output.verbose_print(
                verbose,
                f"Searching for import chains from {source_module} to {forbidden_module}...",
            )
            with settings.TIMER as timer:
                subpackage_chain_data = {
                    "upstream_module": forbidden_module.name,
                    "downstream_module": source_module.name,
                    "chains": [],
                }

                if str(self.allow_indirect_imports).lower() == "true":
                    chains = self._get_direct_chains(
                        source_module,
                        forbidden_module,
                        graph,
                        as_packages,
                    )
                else:
                    chains = graph.find_shortest_chains(
                        importer=source_module.name,
                        imported=forbidden_module.name,
                        as_packages=as_packages,
                        # If one module contains the other, imports within the overlap are allowed.
                        ignore_overlap=as_packages,
                    )
                if chains:
                    is_kept = False
                    for chain in sorted(chains):
                        chain_data = []
                        for importer, imported in [
                            (chain[i], chain[i + 1]) for i in range(len(chain) - 1)
                        ]:
                            import_details = graph.get_import_details(
                                importer=importer, imported=imported
                            )
                            line_numbers = tuple(j["line_number"] for j in import_details)
                            chain_data.append(
                                {
                                    "importer": importer,
                                    "imported": imported,
                                    "line_numbers": line_numbers,
                                }
                            )
                        subpackage_chain_data["chains"].append(chain_data)  # type: ignore
            if subpackage_chain_data["chains"]:
                invalid_chains.append(subpackage_chain_data)
            if verbose:
                chain_count = len(subpackage_chain_data["chains"])
                pluralized = "s" if chain_count != 1 else ""
                duration = rendering.format_duration(timer.duration_in_ms)
                output.print(
                    f"Found {chain_count} illegal chain{pluralized} in {duration}.",
                )

        # Sorting by upstream and downstream module ensures that the output is deterministic
        # and that the same upstream and downstream modules are always adjacent in the output.
        def chain_sort_key(chain_data):
            return (chain_data["upstream_module"], chain_data["downstream_module"])

        return ContractCheck(
            kept=is_kept,
            warnings=list(import_removal.warnings),
            ignored_import_count=import_removal.ignored_import_count,
            metadata={"invalid_chains": sorted(invalid_chains, key=chain_sort_key)},
        )

    def render_broken_contract(self, check: ContractCheck) -> None:
        count = 0
        for chains_data in check.metadata["invalid_chains"]:
            downstream, upstream = (
                chains_data["downstream_module"],
                chains_data["upstream_module"],
            )
            output.print_error(f"{downstream} is not allowed to import {upstream}:")
            output.new_line()
            count += len(chains_data["chains"])
            for chain in chains_data["chains"]:
                first_line = True
                for direct_import in chain:
                    importer, imported = (
                        direct_import["importer"],
                        direct_import["imported"],
                    )
                    line_numbers = format_line_numbers(direct_import["line_numbers"])
                    import_string = f"{importer} -> {imported} ({line_numbers})"
                    if first_line:
                        output.print_error(f"-   {import_string}", bold=False)
                        first_line = False
                    else:
                        output.indent_cursor()
                        output.print_error(import_string, bold=False)
                output.new_line()

            output.new_line()

        contract_utils.render_broken_contract_guidance(self.broken_contract_guidance)  # type: ignore

    def _check_all_modules_exist_in_graph(
        self, modules: Iterable[Module], graph: ImportGraph
    ) -> None:
        for module in modules:
            if module.name not in graph.modules:
                raise ValueError(f"Module '{module.name}' does not exist.")

    def _validate_external_forbidden_modules(
        self, external_forbidden_modules: Iterable[Module]
    ) -> None:
        if external_forbidden_modules:
            if self._graph_was_built_with_externals():
                for module in external_forbidden_modules:
                    if module.root_package_name != module.name:
                        raise ValueError(
                            f"Invalid forbidden module {module}: "
                            "subpackages of external packages are not valid."
                        )
            else:
                raise ValueError(
                    "The top level configuration must have include_external_packages=True "
                    "when there are external forbidden modules."
                )

    def _partition_modules_by_whether_they_are_internal(
        self, modules: Iterable[Module]
    ) -> tuple[set[Module], set[Module]]:
        internal_modules: set[Module] = set()
        external_modules: set[Module] = set()

        root_packages = [Module(name) for name in self.session_options["root_packages"]]
        for module in modules:
            if any(module.is_in_package(root_package) for root_package in root_packages):
                internal_modules.add(module)
            else:
                external_modules.add(module)

        return internal_modules, external_modules

    def _graph_was_built_with_externals(self) -> bool:
        raw_value = self.session_options.get("include_external_packages")
        if raw_value is None:
            return False
        return fields.BooleanField().parse(raw_value)

    def _find_modules_to_visit(
        self,
        source_modules: list[Module],
        forbidden_modules: list[Module],
        graph: ImportGraph,
        verbose: bool,
    ) -> list[tuple[Module, Module]]:
        """
        Return the (source module, forbidden module) pairs to search for chains between,
        sorted by source module name and then forbidden module name.

        We only need to search for chains between pairs that are actually connected. A quick check
        finds those with a single query per module on the smaller side (the source modules or the
        forbidden modules), instead of searching for chains between every pair.

        In verbose mode we report on every pair of modules, so all the pairs are returned and the
        quick check is skipped.
        """
        sorted_source_modules = sorted(source_modules, key=lambda module: module.name)
        sorted_forbidden_modules = sorted(forbidden_modules, key=lambda module: module.name)

        if verbose:
            return list(itertools.product(sorted_source_modules, sorted_forbidden_modules))

        source_module_names = {module.name for module in source_modules}
        forbidden_module_names = {module.name for module in forbidden_modules}
        as_packages: bool = self.as_packages  # type: ignore
        direct = str(self.allow_indirect_imports).lower() == "true"

        pair_names: set[tuple[str, str]] = set()
        if len(source_modules) <= len(forbidden_modules):
            for source_module in source_modules:
                if direct:
                    imported_names = graph.find_modules_directly_imported_by(
                        source_module.name, as_package=as_packages
                    )
                else:
                    imported_names = graph.find_upstream_modules(
                        source_module.name, as_package=as_packages
                    )
                if as_packages:
                    # Importing a descendant of a forbidden module is importing the forbidden module
                    imported_names = _expand_to_ancestors(imported_names)
                for forbidden_name in imported_names & forbidden_module_names:
                    pair_names.add((source_module.name, forbidden_name))
        else:
            # With more source modules than forbidden modules, it's cheaper to query from the
            # forbidden side.
            for forbidden_module in forbidden_modules:
                if direct:
                    importer_names = graph.find_modules_that_directly_import(
                        forbidden_module.name, as_package=as_packages
                    )
                else:
                    importer_names = graph.find_downstream_modules(
                        forbidden_module.name, as_package=as_packages
                    )
                if as_packages:
                    # A descendant of a source module importing is the source module importing
                    importer_names = _expand_to_ancestors(importer_names)
                for source_name in importer_names & source_module_names:
                    pair_names.add((source_name, forbidden_module.name))

        if as_packages:
            # The quick check can't see imports within the source module, which is where a
            # forbidden module that overlaps with it may be imported from. So always visit those.
            for source_name in source_module_names:
                for ancestor_or_self in _get_name_and_ancestors(source_name):
                    if ancestor_or_self in forbidden_module_names:
                        pair_names.add((source_name, ancestor_or_self))
            for forbidden_name in forbidden_module_names:
                for ancestor_or_self in _get_name_and_ancestors(forbidden_name):
                    if ancestor_or_self in source_module_names:
                        pair_names.add((ancestor_or_self, forbidden_name))

        return [(Module(source), Module(forbidden)) for source, forbidden in sorted(pair_names)]

    @staticmethod
    def _print_match_counts(
        title: str,
        match_counts: Iterable[tuple[ImportExpression, int]],
        verbose: bool,
    ) -> None:
        match_counts = list(match_counts)
        if not match_counts:
            return
        output.verbose_print(verbose, f"{title}:")
        for expression, count in match_counts:
            noun = "import" if count == 1 else "imports"
            output.verbose_print(verbose, f"  {expression} ({count} matching {noun})")

    def _get_direct_chains(
        self,
        source_package: Module,
        forbidden_package: Module,
        graph: ImportGraph,
        as_packages: bool,
    ) -> set[tuple[str, ...]]:
        chains: set[tuple[str, ...]] = set()
        source_modules = (
            self._get_all_modules_in_package(source_package, graph)
            if as_packages
            else {source_package}
        )
        forbidden_modules = (
            self._get_all_modules_in_package(forbidden_package, graph)
            if as_packages
            else {forbidden_package}
        )
        # If one package contains the other, ignore the shared modules in the outer package.
        shared_modules = source_modules & forbidden_modules
        if len(source_modules) >= len(forbidden_modules):
            source_modules -= shared_modules
        else:
            forbidden_modules -= shared_modules
        for source_module in source_modules:
            imported_module_names = graph.find_modules_directly_imported_by(source_module.name)
            for imported_module_name in imported_module_names:
                imported_module = Module(imported_module_name)
                if imported_module in forbidden_modules:
                    chains.add((source_module.name, imported_module.name))
        return chains

    def _get_all_modules_in_package(self, module: Module, graph: ImportGraph) -> set[Module]:
        """
        Return all the modules in the supplied module, including itself.

        If the module is squashed, it will be treated as a single module.
        """
        importer_modules = {module}
        if not graph.is_module_squashed(module.name):
            importer_modules |= {Module(m) for m in graph.find_descendants(module.name)}
        return importer_modules


def _expand_to_ancestors(names: Iterable[str]) -> set[str]:
    """
    Return the supplied module names, together with the names of all their ancestors.
    """
    return {
        ancestor_or_self for name in names for ancestor_or_self in _get_name_and_ancestors(name)
    }


def _get_name_and_ancestors(name: str) -> Iterator[str]:
    """
    Yield the module name, followed by the names of each of its ancestors.
    """
    while True:
        yield name
        if "." not in name:
            return
        name = name.rsplit(".", 1)[0]
