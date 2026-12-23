"""
Module for public-facing Python functions.
"""

from __future__ import annotations

from importlinter.application import use_cases
from importlinter.domain.user_options import UserOptionsDict

from . import configuration

configuration.configure()


def read_configuration(config_filename: str | None = None) -> UserOptionsDict:
    """
    Return a dictionary (see UserOptionsDict) containing configuration from the supplied file.

    If no filename is supplied, look in the default location
    (see importlinter.cli.lint_imports).

    The dictionary has two keys:
        "session_options": dictionary of the top level configuration (see SessionOptionsDict):
            "root_packages": list of the root package names (str). A single "root_package"
                             option is normalised to a one-item list.
            "include_external_packages": bool, defaulting to False.
            "exclude_type_checking_imports": bool, defaulting to False.
            "contract_types": list of plugin contract types (str), defaulting to an empty list.
        "contracts_options": list of dictionaries, one for each contract, keyed with:
            "name": the name of the contract (str).
            "type": the type of the contract (str).
            (Any other contract-specific configuration.)

    This function is designed for use by external projects wishing to
    analyse the contracts themselves, e.g. to track the number of
    ignored imports.

    Raises:
        FileNotFoundError if no configuration file could be found.
    """
    user_options = use_cases.read_user_options(config_filename)
    return {
        "session_options": user_options.session_options.to_dict(),
        "contracts_options": user_options.contracts_options,
    }
