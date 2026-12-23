import dataclasses
from collections.abc import Mapping, Sequence
from typing import Any

from ..domain.user_options import SessionOptionsDict
from ..domain.fields import BooleanField, ValidationError


class InvalidUserOptions(Exception):
    pass


@dataclasses.dataclass(frozen=True)
class SessionOptions:
    """
    General options relating to the running of the linter.

    Use from_dict to build this from raw configuration, and to_dict to get back the
    dictionary representation that is passed to contracts and returned from the public API.
    """

    root_packages: tuple[str, ...]
    include_external_packages: bool = False
    exclude_type_checking_imports: bool = False
    contract_types: tuple[str, ...] = ()
    filename: dataclasses.InitVar[str | None] = None
    """
    The file the options came from. Only used in error messages; it is not stored.
    """

    def __post_init__(self, filename: str | None) -> None:
        if not self.root_packages:
            location = f" in {filename}" if filename else ""
            raise InvalidUserOptions(f"Invalid root packages{location}: must not be empty.")

    @classmethod
    def from_dict(cls, raw: Mapping[str, object], filename: str | None = None) -> "SessionOptions":
        """
        Build session options from raw configuration.

        Options that Import Linter doesn't recognise are ignored.

        Booleans may be supplied as booleans, or as strings in
        any case (e.g. "True", "true" or "TRUE").

        Args:
            raw:      The raw options.
            filename: The file the options came from, used in error messages.

        Raises:
            InvalidUserOptions if root packages are missing, or an option is invalid.
        """
        location = f" in {filename}" if filename else ""
        if "root_packages" in raw:
            root_packages = _parse_string_list(raw["root_packages"], "root_packages", location)
        elif "root_package" in raw:
            root_packages = _parse_string_list(raw["root_package"], "root_package", location)
        else:
            raise InvalidUserOptions(
                f"Missing 'root_package' or 'root_packages' option{location}."
            )

        return cls(
            root_packages=root_packages,
            include_external_packages=_parse_bool(raw, "include_external_packages", location),
            exclude_type_checking_imports=_parse_bool(
                raw, "exclude_type_checking_imports", location
            ),
            contract_types=(
                _parse_string_list(raw["contract_types"], "contract_types", location)
                if "contract_types" in raw
                else ()
            ),
            filename=filename,
        )

    def to_dict(self) -> SessionOptionsDict:
        """
        Return the dictionary representation of the options.
        """
        return SessionOptionsDict(
            root_packages=list(self.root_packages),
            include_external_packages=self.include_external_packages,
            exclude_type_checking_imports=self.exclude_type_checking_imports,
            contract_types=list(self.contract_types),
        )


def _parse_string_list(value: object, option_name: str, location: str) -> tuple[str, ...]:
    if isinstance(value, str):
        # A blank value (e.g. "root_packages =" in an INI file) means nothing was supplied.
        return (value,) if value.strip() else ()
    if isinstance(value, list | tuple) and all(isinstance(item, str) for item in value):
        return tuple(value)
    raise InvalidUserOptions(
        f"Invalid '{option_name}'{location}: expected a string or a list of strings."
    )


def _parse_bool(raw: Mapping[str, object], option_name: str, location: str) -> bool:
    if option_name not in raw:
        return False
    try:
        return BooleanField().parse(raw[option_name])
    except ValidationError as e:
        raise InvalidUserOptions(f"Invalid '{option_name}'{location}: {e.message}") from e


@dataclasses.dataclass(frozen=True)
class UserOptions:
    """
    Configuration supplied by the end user.
    """

    session_options: SessionOptions
    """
    General options relating to the running of the linter.
    """

    contracts_options: Sequence[Mapping[str, Any]]
    """
    List of the options that will be used to build the contracts.
    """
