import pytest

from importlinter.domain import fields
from importlinter.domain.contract import (
    Contract,
    ContractRegistry,
    DeprecatedOption,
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


class ContractWithDeprecatedOptions(Contract):
    new_foo = MyField(required=False)
    new_bar = MyField(required=False)

    deprecated_options = {
        "old_foo": DeprecatedOption(replacement="new_foo"),
        "old_bar": DeprecatedOption(replacement="new_bar", guidance="Some guidance."),
    }

    def check(self, *args, **kwargs):
        raise NotImplementedError

    def render_broken_contract(self, *args, **kwargs):
        raise NotImplementedError


class TestDeprecatedOptions:
    def test_new_names_do_not_warn(self):
        contract = ContractWithDeprecatedOptions(
            name="My contract",
            session_options={},
            contract_options={"new_foo": "foo value", "new_bar": "bar value"},
        )

        assert contract.new_foo == "foo value"
        assert contract.new_bar == "bar value"
        assert contract.deprecation_warnings == []

    def test_deprecated_names_populate_replacement_fields_and_warn(self):
        contract = ContractWithDeprecatedOptions(
            name="My contract",
            session_options={},
            contract_options={"old_foo": "foo value", "old_bar": "bar value"},
        )

        assert contract.new_foo == "foo value"
        assert contract.new_bar == "bar value"
        assert contract.deprecation_warnings == [
            "The 'old_foo' option is deprecated. Use 'new_foo' instead.",
            "The 'old_bar' option is deprecated. Use 'new_bar' instead. Some guidance.",
        ]

    def test_deprecated_name_is_not_stored_as_attribute(self):
        contract = ContractWithDeprecatedOptions(
            name="My contract", session_options={}, contract_options={"old_foo": "foo value"}
        )

        assert not hasattr(contract, "old_foo")

    def test_deprecated_name_alongside_replacement_is_an_error(self):
        with pytest.raises(InvalidContractOptions) as exc_info:
            ContractWithDeprecatedOptions(
                name="My contract",
                session_options={},
                contract_options={"old_foo": "a", "new_foo": "b"},
            )

        assert exc_info.value.errors == {
            "old_foo": "'old_foo' is deprecated and cannot be used together with 'new_foo'."
        }

    def test_invalid_value_for_deprecated_name_is_reported_against_replacement(self):
        with pytest.raises(InvalidContractOptions) as exc_info:
            ContractWithDeprecatedOptions(
                name="My contract",
                session_options={},
                contract_options={"old_foo": "something invalid"},
            )

        assert exc_info.value.errors == {"new_foo": '"something invalid" is not a valid value.'}

    @pytest.mark.parametrize("typo", ["new_fooo", "old_fooo"])
    def test_typo_suggests_current_name_not_deprecated_name(self, typo):
        with pytest.raises(InvalidContractOptions) as exc_info:
            ContractWithDeprecatedOptions(
                name="My contract", session_options={}, contract_options={typo: "a"}
            )

        assert exc_info.value.errors == {typo: "Unrecognized option. Did you mean 'new_foo'?"}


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
