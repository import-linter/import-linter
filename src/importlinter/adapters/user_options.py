import abc
import configparser
import tomllib
from pathlib import Path
from typing import Any

from importlinter.application import file_finding
from importlinter.application.app_config import settings
from importlinter.application.ports import user_options as ports
from importlinter.application.user_options import (
    InvalidUserOptions,
    SessionOptions,
    UserOptions,
)


class AbstractUserOptionReader(ports.UserOptionReader):
    potential_config_filenames: list[str]

    def read_options(self, config_filename: str | None = None) -> UserOptions | None:
        if config_filename:
            config_filenames = file_finding.find_any(config_filename)
            if not config_filenames:
                # If we specify a filename, raise an exception.
                raise FileNotFoundError(f"Could not find {config_filename}.")
        else:
            config_filenames = file_finding.find_any(*self.potential_config_filenames)
            if not config_filenames:
                return None

        for config_filename in config_filenames:
            try:
                options = self._read_config_filename(config_filename)
            except UnicodeDecodeError as e:
                raise InvalidUserOptions(
                    f"Could not decode configuration file '{config_filename}' as UTF-8: {e.reason}."
                ) from e
            if options:
                return options

        return None

    @abc.abstractmethod
    def _read_config_filename(self, config_filename: str) -> UserOptions | None:
        raise NotImplementedError


class IniFileUserOptionReader(AbstractUserOptionReader):
    """
    Reader that looks for and parses the contents of INI files.
    """

    potential_config_filenames = ["setup.cfg", ".importlinter"]
    section_name = "importlinter"

    def _read_config_filename(self, config_filename: str) -> UserOptions | None:
        config = configparser.ConfigParser()
        file_contents = settings.FILE_SYSTEM.read(config_filename, encoding="utf-8")
        config.read_string(file_contents)
        if self.section_name in config.sections():
            return self._build_from_config(config, config_filename)
        return None

    def _build_from_config(
        self, config: configparser.ConfigParser, config_filename: str
    ) -> UserOptions:
        session_options = self._clean_section_config(dict(config[self.section_name]))
        contract_options = []
        for section_name in config.sections():
            if section_name.startswith(f"{self.section_name}:"):
                contract_option = {"id": section_name.split(":")[-1]}
                contract_option.update(self._clean_section_config(dict(config[section_name])))
                contract_options.append(contract_option)
        return UserOptions(
            session_options=SessionOptions.from_dict(session_options, config_filename),
            contracts_options=contract_options,
        )

    @staticmethod
    def _clean_section_config(section_config: dict[str, Any]) -> dict[str, Any]:
        section_dict: dict[str, Any] = {}
        for key, value in section_config.items():
            if "\n" not in value:
                section_dict[key] = value
            else:
                section_dict[key] = value.strip().split("\n")
        return section_dict


class TomlFileUserOptionReader(AbstractUserOptionReader):
    """
    Reader that looks for and parses the contents of TOML files.
    """

    potential_config_filenames = [
        "pyproject.toml",
        "importlinter.toml",
    ]

    def _read_config_filename(self, config_filename: str) -> UserOptions | None:
        file_contents = settings.FILE_SYSTEM.read(config_filename, encoding="utf-8")
        data = tomllib.loads(file_contents)

        session_options = self._extract_session_options(config_filename, data)
        if not session_options:
            return None

        contracts = session_options.pop("contracts", [])
        if not isinstance(contracts, list) or not all(isinstance(c, dict) for c in contracts):
            raise InvalidUserOptions(
                f"Invalid 'contracts' in '{config_filename}': expected an array of tables, "
                "e.g. '[[tool.importlinter.contracts]]' (or '[[contracts]]' in a flat TOML config)."
            )

        for contract in contracts:
            self._normalize_booleans(contract)

        return UserOptions(
            session_options=SessionOptions.from_dict(session_options, config_filename),
            contracts_options=contracts,
        )

    @staticmethod
    def _extract_session_options(config_filename: str, data: dict[str, Any]) -> dict[str, Any]:
        tool_data = data.get("tool", {})
        if isinstance(tool_data, dict) and "importlinter" in tool_data:
            importlinter_data = tool_data["importlinter"]
            return importlinter_data if isinstance(importlinter_data, dict) else {}
        if Path(config_filename).name == "pyproject.toml":
            return {}
        # Treat the file as flat config only if it looks like Import Linter configuration, so
        # that unrelated TOML files get the usual "Could not read any configuration" error.
        if "root_package" in data or "root_packages" in data:
            return data
        return {}

    def _normalize_booleans(self, data: dict) -> None:
        for key, value in data.items():
            if isinstance(value, bool):
                data[key] = str(value)
