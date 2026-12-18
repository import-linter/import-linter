import re

import pytest

from importlinter.application.user_options import (
    InvalidUserOptions,
    SessionOptions,
    UserOptions,
)


def test_user_options_returns_false_on_unsupported_type_for_equality():
    options = UserOptions(
        session_options=SessionOptions.from_dict({"root_package": "foo"}), contracts_options=[]
    )
    result = options == 1
    assert result is False


class TestSessionOptions:
    def test_root_package_is_normalised_to_root_packages(self):
        options = SessionOptions.from_dict({"root_package": "mypackage"})

        assert options.root_packages == ("mypackage",)
        assert options.to_dict()["root_packages"] == ["mypackage"]

    def test_root_packages_takes_precedence_over_root_package(self):
        options = SessionOptions.from_dict(
            {"root_package": "one", "root_packages": ["two", "three"]}
        )

        assert options.to_dict()["root_packages"] == ["two", "three"]

    def test_missing_root_packages_is_invalid(self):
        with pytest.raises(
            InvalidUserOptions, match="Missing 'root_package' or 'root_packages' option."
        ):
            SessionOptions.from_dict({"foo": "bar"})

    @pytest.mark.parametrize(
        "option_name, value",
        [
            ("root_packages", []),
            ("root_package", []),
            ("root_package", ""),
            ("root_packages", " "),
        ],
    )
    def test_empty_root_packages_is_invalid(self, option_name, value):
        with pytest.raises(InvalidUserOptions, match="Invalid root packages: must not be empty."):
            SessionOptions.from_dict({option_name: value})

    def test_empty_root_packages_is_invalid_when_constructed_directly(self):
        with pytest.raises(InvalidUserOptions, match="in foo.toml: must not be empty."):
            SessionOptions(root_packages=(), filename="foo.toml")

    @pytest.mark.parametrize("value", (5, ["one", 2], {"one": "two"}))
    def test_invalid_root_packages_type(self, value):
        with pytest.raises(InvalidUserOptions, match="Invalid 'root_packages'"):
            SessionOptions.from_dict({"root_packages": value})

    @pytest.mark.parametrize(
        "value, expected",
        (
            (True, True),
            ("True", True),
            ("true", True),
            (False, False),
            ("False", False),
            ("false", False),
            ("tRuE", True),
        ),
    )
    def test_booleans(self, value, expected):
        options = SessionOptions.from_dict(
            {
                "root_package": "mypackage",
                "include_external_packages": value,
                "exclude_type_checking_imports": value,
            }
        )

        assert options.include_external_packages is expected
        assert options.exclude_type_checking_imports is expected
        assert options.to_dict() == {
            "root_packages": ["mypackage"],
            "include_external_packages": expected,
            "exclude_type_checking_imports": expected,
            "contract_types": [],
        }

    def test_booleans_default_to_false(self):
        options = SessionOptions.from_dict({"root_package": "mypackage"})

        assert options.to_dict() == {
            "root_packages": ["mypackage"],
            "include_external_packages": False,
            "exclude_type_checking_imports": False,
            "contract_types": [],
        }

    def test_blank_contract_types_means_no_contract_types(self):
        options = SessionOptions.from_dict({"root_package": "mypackage", "contract_types": ""})

        assert options.contract_types == ()

    def test_contract_types(self):
        options = SessionOptions.from_dict(
            {"root_package": "mypackage", "contract_types": ["foo: path.to.Foo"]}
        )

        assert options.contract_types == ("foo: path.to.Foo",)
        assert options.to_dict()["contract_types"] == ["foo: path.to.Foo"]

    def test_unrecognised_options_are_ignored(self):
        options = SessionOptions.from_dict({"root_package": "mypackage", "foo": "bar"})

        assert options == SessionOptions.from_dict({"root_package": "mypackage"})
        assert "foo" not in options.to_dict()

    @pytest.mark.parametrize(
        "option_name", ("include_external_packages", "exclude_type_checking_imports")
    )
    @pytest.mark.parametrize(
        "invalid_value, expected_detail",
        (
            ("yes", "Could not parse a boolean from 'yes'."),
            (1, "Could not parse a boolean from '1'."),
            (["true", "false"], "Expected a single value, got multiple values."),
        ),
    )
    def test_invalid_booleans(self, option_name, invalid_value, expected_detail):
        with pytest.raises(
            InvalidUserOptions, match=re.escape(f"Invalid '{option_name}': {expected_detail}")
        ):
            SessionOptions.from_dict({"root_package": "mypackage", option_name: invalid_value})

    def test_errors_include_filename_if_supplied(self):
        with pytest.raises(
            InvalidUserOptions,
            match=re.escape(
                "Invalid 'exclude_type_checking_imports' in extra.ini: "
                "Could not parse a boolean from 'TRUE_TYPO'."
            ),
        ):
            SessionOptions.from_dict(
                {"root_package": "mypackage", "exclude_type_checking_imports": "TRUE_TYPO"},
                filename="extra.ini",
            )
