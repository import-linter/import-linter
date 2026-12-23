from collections.abc import Mapping, Sequence
from typing import TypedDict


class SessionOptionsDict(TypedDict):
    root_packages: Sequence[str]
    include_external_packages: bool
    exclude_type_checking_imports: bool
    contract_types: Sequence[str]


class UserOptionsDict(TypedDict):
    """
    The options supplied in a configuration file.
    """

    session_options: SessionOptionsDict
    """
    The session-level (top level) options.
    """

    contracts_options: Sequence[Mapping[str, object]]
    """
    The contract-level options.
    Each has at least a "name" and a "type", along with
    any contract-specific configuration.
    """
