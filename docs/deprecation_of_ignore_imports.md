# Deprecation of `ignore_imports`

Import Linter 2.18 deprecated the `ignore_imports` and `unmatched_ignore_imports_alerting` contract options.
This page explains the change, and provides [a guide for migrating to the new options](#how-to-migrate). 

## Background

In Import Linter 2.17 and earlier, `ignore_imports` was an option used by contracts to ignore imports before checking.

Here's an example:

=== "INI"
    ```ini hl_lines="6-8"
    [importlinter:contract:green-api]
    name = Blue can only import green via green.api
    type = forbidden
    source_modules = blue
    forbidden_modules = green
    ignore_imports = 
        blue.** -> green.api
        blue.bad -> green.internal
    ```

=== "pyproject.toml"
    ```toml  hl_lines="6-9"
    [[tool.importlinter.contracts]]
    name = "Blue can only import green via green.api"
    type = "forbidden"
    source_modules = ["blue"]
    forbidden_modules = ["green"]
    ignore_imports = [
        "blue.** -> green.api",
        "blue.bad -> green.internal",
    ]
    ```

=== "importlinter.toml"
    ```toml  hl_lines="6-9"
    [[contracts]]
    name = "Blue can only import green via green.api"
    type = "forbidden"
    source_modules = ["blue"]
    forbidden_modules = ["green"]
    ignore_imports = [
        "blue.** -> green.api",
        "blue.bad -> green.internal",
    ]
    ```

The problem with this option is it was used to express two different things:

1. Valid imports that were part of the architectural design.
2. Technical debt that should be removed later.

### Splitting the option into two

The new form consists of two different options, one for each of these:

- `allowed_imports` is for intended parts of the architecture.
- `silenced_imports` is for technical debt.

Here's how the contracts from earlier look with the new options:

=== "INI"
    ```ini hl_lines="6-10"
    [importlinter:contract:green-api]
    name = Blue can only import green via green.api
    type = forbidden
    source_modules = blue
    forbidden_modules = green
    allowed_imports =
        blue.** -> green.api
    silenced_imports =
        blue.bad -> green.internal
    ```

=== "pyproject.toml"
    ```toml  hl_lines="6-12"
    [[tool.importlinter.contracts]]
    name = "Blue can only import green via green.api"
    type = "forbidden"
    source_modules = ["blue"]
    forbidden_modules = ["green"]
    allowed_imports = [
        "blue.** -> green.api",
    ]
    silenced_imports = [
        "blue.bad -> green.internal",
    ]
    ```

=== "importlinter.toml"
    ```toml  hl_lines="6-12"
    [[contracts]]
    name = "Blue can only import green via green.api"
    type = "forbidden"
    source_modules = ["blue"]
    forbidden_modules = ["green"]
    allowed_imports = [
        "blue.** -> green.api",
    ]
    silenced_imports = [
        "blue.bad -> green.internal",
    ]
    ```

When running the linter, the output will display a count of any _silenced_ imports, but not _allowed_ imports. For example:

```
Blue can only import green via green.api KEPT (1 silenced import)
```

### The `unmatched_ignore_imports_alerting` option

The `unmatched_ignore_imports_alerting` option has been renamed to `unmatched_import_expression_alerting`.

The new option controls the alerting behavior for both `allowed_imports` and `silenced_imports`.

## How to migrate

In all of your contracts:

1. Rename `ignore_imports` to `silenced_imports`.
2. Rename `unmatched_ignore_imports_alerting` to `unmatched_import_expression_alerting`.
3. Optionally, move any imports that are not technical debt into a option called `allowed_imports`.
