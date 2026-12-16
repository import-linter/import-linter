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
    The result of removing a set of ignored and/or allowed imports from a graph.

    Attributes:
        removed_imports: Every import that was removed from the graph.
        warnings:        Any warnings to be surfaced to the user.
        ignored_imports: The removed imports that matched an ignored import expression. An import
                         that is also allowed is still counted here: allowed and ignored imports
                         are assessed independently.
        allowed_match_counts, ignored_match_counts:
                         For each distinct allowed / ignored import expression, in the order
                         supplied, the number of imports in the graph that it matched.
    """

    removed_imports: frozenset[DirectImport]
    warnings: tuple[str, ...]
    ignored_imports: frozenset[DirectImport] = frozenset()
    allowed_match_counts: tuple[tuple[ImportExpression, int], ...] = ()
    ignored_match_counts: tuple[tuple[ImportExpression, int], ...] = ()

    @property
    def ignored_import_count(self) -> int:
        return len(self.ignored_imports)


def remove_ignored_imports(
    graph: ImportGraph,
    ignored_imports: Sequence[ImportExpression] | None,
    unmatched_alerting: AlertLevel,
) -> list[str]:
    """
    Remove any ignored imports from the graph.

    Args:
        graph:              The graph that is being checked by a contract.
        ignored_imports:     Any import expressions that indicate imports to ignore.
        unmatched_alerting: An AlertLevel that indicates how to handle any import expressions that
                            don't match any imports. AlertLevel.NONE will ignore them,
                            AlertLevel.WARN will warn for each one, and AlertLevel.ERROR will raise
                            a MissingImport with all unmatched imports.

    Returns:
        A list of any warnings to be surfaced to the user.
    """
    import_removal = remove_ignored_imports_and_report(graph, ignored_imports, unmatched_alerting)
    return list(import_removal.warnings)


def remove_ignored_imports_and_report(
    graph: ImportGraph,
    ignored_imports: Sequence[ImportExpression] | None,
    unmatched_alerting: AlertLevel,
) -> ImportRemoval:
    """
    Remove any ignored imports from the graph.

    Behaves the same as remove_ignored_imports, except it returns an object
    with more information about what was removed.

    Args:
        graph:              The graph that is being checked by a contract.
        ignored_imports:     Any import expressions that indicate imports to ignore.
        unmatched_alerting: An AlertLevel that indicates how to handle any import expressions that
                            don't match any imports. AlertLevel.NONE will ignore them,
                            AlertLevel.WARN will warn for each one, and AlertLevel.ERROR will raise
                            a MissingImport with all unmatched imports.

    Returns:
        An ImportRemoval, containing the DirectImports that were removed from the graph and any
        warnings to be surfaced to the user.
    """
    imports_to_remove, unresolved_expressions, match_counts = _find_matching_imports(
        graph, ignored_imports
    )

    resolved_warnings = _handle_unresolved_import_expressions(
        [("ignored import", expression) for expression in unresolved_expressions],
        unmatched_alerting,
    )

    _remove_from_graph(graph, imports_to_remove)

    return ImportRemoval(
        removed_imports=frozenset(imports_to_remove),
        warnings=tuple(resolved_warnings),
        ignored_imports=frozenset(imports_to_remove),
        ignored_match_counts=match_counts,
    )


def remove_allowed_and_ignored_imports(
    graph: ImportGraph,
    allowed_imports: Sequence[ImportExpression] | None,
    ignored_imports: Sequence[ImportExpression] | None,
    unmatched_alerting: AlertLevel,
) -> ImportRemoval:
    """
    Remove any allowed and ignored imports from the graph.

    Allowed imports are part of the intended design; ignored imports are exceptions to the
    contract (e.g. technical debt). Both are removed from the graph so that they don't break the
    contract, but only ignored imports are counted as such in the returned ImportRemoval. The two
    are assessed independently: an import that matches both an allowed and an ignored import
    expression is counted as ignored, and each expression's match count includes it.

    Args:
        graph:              The graph that is being checked by a contract.
        allowed_imports:    Any import expressions that indicate allowed imports. Any that don't match
                            any imports are not reported.
        ignored_imports:    Any import expressions that indicate imports to ignore.
        unmatched_alerting: An AlertLevel that indicates how to handle any ignored import
                            expressions that don't match any imports. AlertLevel.NONE will ignore
                            them, AlertLevel.WARN will warn for each one, and AlertLevel.ERROR will
                            raise a MissingImport with all unmatched imports.

    Returns:
        An ImportRemoval, containing the DirectImports that were removed from the graph, the
        subset of those that were ignored, and any warnings to be surfaced to the user.
    """
    allowed, _, allowed_match_counts = _find_matching_imports(graph, allowed_imports)
    ignored, unresolved_ignored, ignored_match_counts = _find_matching_imports(
        graph, ignored_imports
    )

    # Allowed imports are never reported as unmatched: it's fine for them not to be present.
    resolved_warnings = _handle_unresolved_import_expressions(
        [("ignored import", expression) for expression in unresolved_ignored],
        unmatched_alerting,
    )

    imports_to_remove = allowed | ignored
    _remove_from_graph(graph, imports_to_remove)

    return ImportRemoval(
        removed_imports=frozenset(imports_to_remove),
        warnings=tuple(resolved_warnings),
        ignored_imports=frozenset(ignored),
        allowed_match_counts=allowed_match_counts,
        ignored_match_counts=ignored_match_counts,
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
) -> tuple[set[DirectImport], list[ImportExpression], tuple[tuple[ImportExpression, int], ...]]:
    """
    Find the imports in the graph that match the supplied import expressions.

    Returns:
        - The matching imports.
        - Any expressions that didn't match any imports (deduplicated, in the order supplied).
        - The number of imports matched by each distinct expression, in the order supplied.
    """
    matching_imports: set[DirectImport] = set()
    unresolved_expressions: list[ImportExpression] = []
    match_counts: list[tuple[ImportExpression, int]] = []
    seen: set[ImportExpression] = set()
    for import_expression in import_expressions or []:
        if import_expression in seen:
            continue
        seen.add(import_expression)
        matched_imports = graph.find_matching_direct_imports(
            import_expression=str(import_expression)
        )
        expression_matches = {
            DirectImport(
                importer=Module(matched_import["importer"]),
                imported=Module(matched_import["imported"]),
            )
            for matched_import in matched_imports
        }
        matching_imports.update(expression_matches)
        match_counts.append((import_expression, len(expression_matches)))
        if not expression_matches:
            unresolved_expressions.append(import_expression)
    return matching_imports, unresolved_expressions, tuple(match_counts)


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
                     import it describes (e.g. "allowed import"), used in the message.

    Returns:
        A list of any warnings to be surfaced to the user.
    """
    if alert_level is AlertLevel.NONE:
        return []
    if not expressions:
        return []

    messages = [f"No matches for {kind} {expression}." for kind, expression in expressions]
    if alert_level is AlertLevel.WARN:
        return messages
    else:  # AlertLevel.ERROR
        raise MissingImport("\n".join(messages))
