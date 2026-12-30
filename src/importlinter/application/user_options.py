from typing import Any


class InvalidUserOptions(Exception):
    pass


class InvalidContractConfiguration(InvalidUserOptions):
    """
    Exception if a contract in the user's configuration could not be turned into a Contract.

    Arguments:
        - errors:   Messages keyed with the name of the contract option they relate to.
        - contract: How to refer to the contract, e.g. 'Contract "Foo"'.
        - filename: The file containing the contract, as it should be displayed to the user.
                    None if the file isn't known.
    """

    def __init__(
        self,
        errors: dict[str, str],
        contract: str,
        filename: str | None = None,
    ) -> None:
        self.errors = errors
        self.contract = contract
        self.filename = filename
        super().__init__(
            "\n".join([self.summary, *(f"{option}: {msg}" for option, msg in errors.items())])
        )

    @property
    def summary(self) -> str:
        location = f" in {self.filename}" if self.filename else ""
        return f"{self.contract}{location} is not configured correctly:"


class UserOptions:
    """
    Configuration supplied by the end user.

    Arguments:
        - session_options:   General options relating to the running of the linter.
        - contracts_options: List of the options that will be used to build the contracts.
    """

    def __init__(
        self, session_options: dict[str, Any], contracts_options: list[dict[str, Any]]
    ) -> None:
        self.session_options = session_options
        self.contracts_options = contracts_options

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, UserOptions):
            return False
        return (self.session_options == other.session_options) and (
            self.contracts_options == other.contracts_options
        )
