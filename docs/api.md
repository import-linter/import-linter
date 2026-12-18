# Python API

While it is usually run via the command line, Import Linter offers a Python API for certain functions.

## Reading configuration

```python
>>> from importlinter import api
>>> api.read_configuration()
{
    "session_options": {
        "root_packages": ["importlinter"],
        "include_external_packages": False,
        "exclude_type_checking_imports": False,
        "contract_types": [],
    },
    "contracts_options": [
        {
            "containers": ["importlinter"],
            "layers": [
                "cli",
                "api",
                "configuration",
                "adapters",
                "contracts",
                "application",
                "domain",
            ],
            "name": "Layered architecture",
            "type": "layers",
        }
    ],
}
```

### `read_configuration(config_filename=None)`

Return a dictionary containing configuration from the supplied file.

If no filename is supplied, look in the default location (see [Configure](get_started/configure.md#configuration-file-location)).

This function is designed for use by external projects wishing to
analyse the contracts themselves, e.g. to track the number of
ignored imports.

**Parameters:**

- `config_filename` (str, optional): The path to the file containing the configuration.

**Returns:**

A `UserOptionsDict`, a dictionary with two keys:

- `"session_options"`: a `SessionOptionsDict`, the top level configuration. Note that
  if a single `root_package` is in the configuration, it will be normalised to a single-item
  list of `root_packages`, as shown in the example above. The boolean options
  (`include_external_packages` and `exclude_type_checking_imports`) are always
  present, as booleans, defaulting to `False`. Unrecognised options are ignored.
- `"contracts_options"`: list of dictionaries, one for each contract, keyed with:
    - `"name"`: the name of the contract (str).
    - `"type"`: the type of the contract (str).
    - Any other contract-specific configuration.

**Return type:** `UserOptionsDict`

## Type annotations

The return value of `read_configuration` is described by the following `TypedDict`s, which can be
imported from `importlinter` to annotate your own code. `SessionOptionsDict` is also the type of the
`session_options` passed to custom contract types.

```python
from importlinter import SessionOptionsDict, UserOptionsDict
```

### `UserOptionsDict`

- `session_options` (`SessionOptionsDict`): the top level configuration.
- `contracts_options` (`Sequence[Mapping[str, object]]`): the options for each contract.

### `SessionOptionsDict`

- `root_packages` (`Sequence[str]`): the names of the root packages.
- `include_external_packages` (`bool`).
- `exclude_type_checking_imports` (`bool`).
- `contract_types` (`Sequence[str]`): the custom contract types to register, each in the form
  `"<type name>: <python path to class>"`. An empty list if none are configured.

For example, given a configuration with the following `contract_types` (see
[custom contract types](custom_contract_types.md#step-two-register-the-contract-type)):

```toml
[tool.importlinter]
root_package = "mypackage"
contract_types = [
    "forbidden_import: somepackage.contracts.ForbiddenImportContract"
]
```

the session options will be:

```python
{
    "root_packages": ["mypackage"],
    "include_external_packages": False,
    "exclude_type_checking_imports": False,
    "contract_types": ["forbidden_import: somepackage.contracts.ForbiddenImportContract"],
}
```
