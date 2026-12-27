import pytest

from importlinter.domain import fields
from importlinter.domain.contract import (
    Contract,
    ContractRegistry,
    InvalidContractOptions,
    NoSuchContractType,
)


class MyField(fields.Field):
    def parse(self, raw_data):
        if raw_data == "something invalid":
            raise fields.ValidationError(f'"{raw_data}" is not a valid value.')
        return raw_data


class MyContract(Contract):
    foo = MyField()
    bar = MyField(required=False)
    baz = MyField(default="some default")

    def validate(self) -> None:
        if self.foo == self.baz:
            raise InvalidContractOptions(errors={"baz": "Baz must not equal foo."})

    def check(self, *args, **kwargs):
        raise NotImplementedError

    def render_broken_contract(self, *args, **kwargs):
        raise NotImplementedError


class AnotherContract(Contract):
    def check(self, *args, **kwargs):
        raise NotImplementedError

    def render_broken_contract(self, *args, **kwargs):
        raise NotImplementedError


@pytest.mark.parametrize(
    "contract_options, expected_errors",
    (
        (
            {
                "foo": "The quick brown fox jumps over the lazy dog.",
                "bar": "To be, or not to be.",
            },
            None,  # Valid.
        ),
        ({}, {"foo": "This is a required field."}),  # No data.
        (
            {"foo": "something invalid"},
            {"foo": '"something invalid" is not a valid value.'},
        ),
        ({"foo": "hello", "baz": "hello"}, {"baz": "Baz must not equal foo."}),
        (
            {"foo": "hello", "bazz": "a typo"},
            {"bazz": "Unrecognized option. Did you mean 'baz'?"},
        ),
        ({"foo": "hello", "qux": "unrelated"}, {"qux": "Unrecognized option."}),
        (
            {"bazz": "a typo"},
            {
                "foo": "This is a required field.",
                "bazz": "Unrecognized option. Did you mean 'baz'?",
            },
        ),
    ),
)
def test_contract_validation(contract_options, expected_errors):
    contract_kwargs = dict(
        name="My contract", session_options={}, contract_options=contract_options
    )

    if expected_errors is None:
        contract = MyContract(**contract_kwargs)
        for key, value in contract_options.items():
            assert getattr(contract, key) == value
        return

    try:
        MyContract(**contract_kwargs)
    except InvalidContractOptions as e:
        assert e.errors == expected_errors
    else:
        assert False, "Did not raise InvalidContractOptions."  # pragma: nocover


@pytest.mark.parametrize("provide_value_for_field", (True, False))
def test_contract_populated_with_default(provide_value_for_field):
    contract_options = {"foo": "Something for foo"}
    if provide_value_for_field:
        contract_options["baz"] = expected_value = "a non-default value"
    else:
        expected_value = "some default"

    contract = MyContract(
        name="My contract", session_options={}, contract_options=contract_options
    )

    assert contract.baz == expected_value


def test_common_options_are_recognized():
    contract = MyContract(
        name="My contract",
        session_options={},
        contract_options={"foo": "hello", "id": "my-id", "name": "My contract", "type": "mine"},
    )

    assert contract.foo == "hello"


class SubclassOfMyContract(MyContract):
    pass


def test_options_for_inherited_fields_are_recognized():
    # Fields declared on a parent class are not unrecognized options.
    SubclassOfMyContract(
        name="My contract", session_options={}, contract_options={"foo": "hello", "bar": "x"}
    )


def test_inherited_fields_are_populated():
    contract = SubclassOfMyContract(
        name="My contract", session_options={}, contract_options={"foo": "hello", "bar": "x"}
    )

    assert contract.foo == "hello"
    assert contract.bar == "x"


class TestContractRegistry:
    @pytest.mark.parametrize(
        "name, expected_result",
        (("foo", MyContract), ("bar", AnotherContract), ("baz", NoSuchContractType())),
    )
    def test_registry(self, name, expected_result):
        registry = ContractRegistry()

        registry.register(MyContract, name="foo")
        registry.register(AnotherContract, name="bar")

        if isinstance(expected_result, Exception):
            with pytest.raises(NoSuchContractType):
                registry.get_contract_class(name)
        else:
            assert expected_result == registry.get_contract_class(name)

    @pytest.mark.parametrize(
        "registered_names, requested_name, expected_message",
        (
            (
                ("foo", "bar"),
                "baz",
                (
                    "Unrecognized contract type 'baz'. Did you mean 'bar'? "
                    "Available contract types: bar, foo."
                ),
            ),
            (
                ("foo", "bar"),
                "unrelated",
                "Unrecognized contract type 'unrelated'. Available contract types: bar, foo.",
            ),
            (
                (),
                "baz",
                "Unrecognized contract type 'baz'.",
            ),
            (
                ("layers", "forbidden"),
                123,
                "Unrecognized contract type '123'. Available contract types: forbidden, layers.",
            ),
            (
                ("layers", "forbidden"),
                ["layers"],
                (
                    "Unrecognized contract type '['layers']'. "
                    "Available contract types: forbidden, layers."
                ),
            ),
        ),
    )
    def test_unrecognized_contract_type_message(
        self, registered_names, requested_name, expected_message
    ):
        registry = ContractRegistry()
        for registered_name in registered_names:
            registry.register(MyContract, name=registered_name)

        with pytest.raises(NoSuchContractType) as exc_info:
            registry.get_contract_class(requested_name)

        assert str(exc_info.value) == expected_message


class ContractWithIgnoredImports(MyContract):
    ignored_imports = MyField(required=False)

    def check(self, *args, **kwargs):
        raise NotImplementedError


class TestDeprecatedOptionNames:
    def test_deprecated_name_populates_new_field_and_warns(self):
        contract = ContractWithIgnoredImports(
            name="c", session_options={}, contract_options={"foo": "a", "ignore_imports": "x"}
        )

        assert contract.ignored_imports == "x"
        assert contract.deprecation_warnings == [
            "The 'ignore_imports' option is deprecated. Use 'ignored_imports' instead."
        ]

    def test_new_name_does_not_warn(self):
        contract = ContractWithIgnoredImports(
            name="c", session_options={}, contract_options={"foo": "a", "ignored_imports": "x"}
        )

        assert contract.deprecation_warnings == []

    def test_both_names_is_an_error(self):
        with pytest.raises(InvalidContractOptions) as excinfo:
            ContractWithIgnoredImports(
                name="c",
                session_options={},
                contract_options={"foo": "a", "ignore_imports": "x", "ignored_imports": "y"},
            )

        assert "ignore_imports" in excinfo.value.errors

    def test_deprecated_name_is_unrecognized_for_contracts_without_the_new_field(self):
        with pytest.raises(InvalidContractOptions) as excinfo:
            MyContract(
                name="c", session_options={}, contract_options={"foo": "a", "ignore_imports": "x"}
            )

        assert "ignore_imports" in excinfo.value.errors

    def test_errors_use_the_deprecated_name_the_user_supplied(self):
        with pytest.raises(InvalidContractOptions) as excinfo:
            ContractWithIgnoredImports(
                name="c",
                session_options={},
                contract_options={
                    "foo": "something invalid",
                    "ignore_imports": "something invalid",
                },
            )

        assert set(excinfo.value.errors) == {"foo", "ignore_imports"}
