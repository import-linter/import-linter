import enum
from collections.abc import Sequence
from dataclasses import dataclass

from grimp import ImportGraph

from importlinter.application import output
from importlinter.domain.helpers import MissingImport
from importlinter.domain.imports import DirectImport, ImportExpression, Module


class AlertLevel(enum.Enum):
    NONE = "none"
    WARN = "warn"
    ERROR = "error"


@dataclass(frozen=True)
class ImportRemoval:
    """
    The result of removing allowed and silenced imports from a graph.

    Attributes:
        removed_imports:  Every import that was removed from the graph.
        warnings:         Any warnings to be surfaced to the user.
        silenced_imports: The removed imports that were silenced, rather than allowed. These are
                          known violations of the contract (i.e. technical debt).
    """

    removed_imports: frozenset[DirectImport]
    warnings: tuple[str, ...]
    silenced_imports: frozenset[DirectImport]

    @property
    def silenced_import_count(self) -> int:
        return len(self.silenced_imports)

    @property
    def ignored_import_count(self) -> int:
        """
        Deprecated alias for silenced_import_count.
        """
        return self.silenced_import_count


def remove_ignored_imports(
    graph: ImportGraph,
    ignore_imports: Sequence[ImportExpression] | None,
    unmatched_alerting: AlertLevel,
) -> list[str]:
    """
    Remove any ignored imports from the graph.

    Args:
        graph:              The graph that is being checked by a contract.
        ignore_imports:     Any import expressions that indicate imports to ignore.
        unmatched_alerting: An AlertLevel that indicates how to handle any import expressions that
                            don't match any imports. AlertLevel.NONE will ignore them,
                            AlertLevel.WARN will warn for each one, and AlertLevel.ERROR will raise
                            a MissingImport with all unmatched imports.

    Returns:
        A list of any warnings to be surfaced to the user.
    """
    import_removal = remove_ignored_imports_and_report(graph, ignore_imports, unmatched_alerting)
    return list(import_removal.warnings)


def remove_ignored_imports_and_report(
    graph: ImportGraph,
    ignore_imports: Sequence[ImportExpression] | None,
    unmatched_alerting: AlertLevel,
) -> ImportRemoval:
    """
    Remove any ignored imports from the graph.

    Behaves the same as remove_ignored_imports, except it returns an object
    with more information about what was removed.

    Args:
        graph:              The graph that is being checked by a contract.
        ignore_imports:     Any import expressions that indicate imports to ignore.
        unmatched_alerting: An AlertLevel that indicates how to handle any import expressions that
                            don't match any imports. AlertLevel.NONE will ignore them,
                            AlertLevel.WARN will warn for each one, and AlertLevel.ERROR will raise
                            a MissingImport with all unmatched imports.

    Returns:
        An ImportRemoval, containing the DirectImports that were removed from the graph and any
        warnings to be surfaced to the user.
    """
    imports_to_remove, unresolved_expressions = _find_matching_imports(graph, ignore_imports)

    resolved_warnings = _handle_unresolved_import_expressions(
        [("ignored", expression) for expression in unresolved_expressions],
        unmatched_alerting,
    )

    _remove_from_graph(graph, imports_to_remove)

    return ImportRemoval(
        removed_imports=frozenset(imports_to_remove),
        warnings=tuple(resolved_warnings),
        silenced_imports=frozenset(imports_to_remove),
    )


def remove_imports(
    graph: ImportGraph,
    allowed_imports: Sequence[ImportExpression] | None,
    silenced_imports: Sequence[ImportExpression] | None,
    unmatched_alerting: AlertLevel,
) -> ImportRemoval:
    """
    Remove any allowed or silenced imports from the graph.

    Allowed imports are part of the intended design; silenced imports are known violations of
    the contract (i.e. technical debt). Both are removed from the graph so that they don't
    break the contract, but only silenced imports are counted as such in the returned
    ImportRemoval. If an import matches both an allowed and a silenced import expression, it is
    treated as allowed.

    Args:
        graph:              The graph that is being checked by a contract.
        allowed_imports:    Any import expressions that indicate allowed imports.
        silenced_imports:   Any import expressions that indicate silenced imports.
        unmatched_alerting: An AlertLevel that indicates how to handle any import expressions that
                            don't match any imports. AlertLevel.NONE will ignore them,
                            AlertLevel.WARN will warn for each one, and AlertLevel.ERROR will raise
                            a MissingImport with all unmatched imports.

    Returns:
        An ImportRemoval, containing the DirectImports that were removed from the graph, the
        subset of those that were silenced, and any warnings to be surfaced to the user.
    """
    allowed, unresolved_allowed = _find_matching_imports(graph, allowed_imports)
    silenced, unresolved_silenced = _find_matching_imports(graph, silenced_imports)

    resolved_warnings = _handle_unresolved_import_expressions(
        [("allowed", expression) for expression in unresolved_allowed]
        + [("silenced", expression) for expression in unresolved_silenced],
        unmatched_alerting,
    )

    imports_to_remove = allowed | silenced
    _remove_from_graph(graph, imports_to_remove)

    return ImportRemoval(
        removed_imports=frozenset(imports_to_remove),
        warnings=tuple(resolved_warnings),
        silenced_imports=frozenset(silenced - allowed),
    )


def render_broken_contract_guidance(broken_contract_guidance: str | None) -> None:
    """
    Output any guidance for fixing a broken contract.

    Intended to be called at the end of a contract's render_broken_contract method.

    Args:
        broken_contract_guidance: Guidance supplied by whoever defined the contract.
                                  If there isn't any, nothing is rendered.
    """
    if not broken_contract_guidance:
        return

    output.print(broken_contract_guidance)
    output.new_line()


# Private functions
# -----------------


def _find_matching_imports(
    graph: ImportGraph, import_expressions: Sequence[ImportExpression] | None
) -> tuple[set[DirectImport], list[ImportExpression]]:
    """
    Find the imports in the graph that match the supplied import expressions.

    Returns:
        The matching imports, and any expressions that didn't match any imports (deduplicated,
        in the order supplied).
    """
    matching_imports: set[DirectImport] = set()
    unresolved_expressions: list[ImportExpression] = []
    for import_expression in import_expressions or []:
        matched_imports = graph.find_matching_direct_imports(
            import_expression=str(import_expression)
        )
        if matched_imports:
            matching_imports.update(
                DirectImport(
                    importer=Module(matched_import["importer"]),
                    imported=Module(matched_import["imported"]),
                )
                for matched_import in matched_imports
            )
        elif import_expression not in unresolved_expressions:
            unresolved_expressions.append(import_expression)
    return matching_imports, unresolved_expressions


def _remove_from_graph(graph: ImportGraph, imports_to_remove: set[DirectImport]) -> None:
    for import_to_remove in imports_to_remove:
        graph.remove_import(
            importer=import_to_remove.importer.name,
            imported=import_to_remove.imported.name,
        )


def _handle_unresolved_import_expressions(
    expressions: list[tuple[str, ImportExpression]], alert_level: AlertLevel
) -> list[str]:
    """
    Handle any unresolved import expressions based on the supplied alert level.

    Intended to be called while checking a contract.

    Args:
        expressions: Each unresolved expression, together with a description of the kind of
                     import it describes (e.g. "allowed"), used in the message.

    Returns:
        A list of any warnings to be surfaced to the user.
    """
    if alert_level is AlertLevel.NONE:
        return []
    if not expressions:
        return []

    messages = [f"No matches for {kind} import {expression}." for kind, expression in expressions]
    if alert_level is AlertLevel.WARN:
        return messages
    else:  # AlertLevel.ERROR
        raise MissingImport("\n".join(messages))
