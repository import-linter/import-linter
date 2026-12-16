# Run the linter

To check that your project adheres to the contracts you've defined, run:

```console
lint-imports
```

(Or you can use the alias `import-linter lint` if you prefer.)

**Arguments:**

- `CONFIG_FILES`:
  One or more configuration files to check, in a single run. This overrides the default file search strategy.
  (Optional.)

**Options:**

- `--config`:
  **Deprecated:** pass the config file as a positional `CONFIG_FILES` argument instead.
  The configuration file to use. This overrides the default file search strategy.
  By default it's assumed that the file is an ini-file unless the file extension is `toml`.
  If configuration files are also passed as arguments, this file is checked first.
  (Optional.)
- `--contract`:
  Limit the check to the contract with the supplied id. In INI files, a contract's id is
  the final part of the section header: for example, the id for a contract with a section
  header of `[importlinter:contract:foo]` is `foo`. In TOML files, ids are supplied
  explicitly with an `id` key. If more than one configuration file uses the same id, prefix the id with the
  filename and a colon, e.g. `--contract=path/to/config.ini:foo`. This option may be provided multiple
  times to check more than one contract. (Optional.)
- `--cache-dir`:
  The directory to use for caching. Defaults to `.import_linter_cache`. See [Caching](../caching.md). (Optional.)
- `--no-cache`:
  Disable caching. See [Caching](../caching.md). (Optional.)
- `--debug`:
  Run in debug mode. Exceptions are not swallowed at the top level, so the full stack
  trace can be seen — useful when investigating or reporting a bug. (Optional.)
- `--show-timings`:
  Display the times taken to build the graph and check each contract. (Optional.)
- `--warn-slower-than`:
  Warn about any contract that takes longer than the given number of seconds to check. Slow contracts
  are listed in the warnings section of the output. This does not affect the exit code. (Optional.)
- `--no-logo`:
  Hide the logo at startup. (Optional.)
- `--verbose`:
  Noisily output progress as it goes along. (Optional.)
- `--version`:
  Display the version of Import Linter and exit. (Optional.)

#### Default usage

```console
lint-imports
```

#### Using a different filename or location

```console
lint-imports path/to/alternative-config.ini
```

#### Using multiple configuration files

```console
lint-imports path/to/config-one.ini path/to/config-two.ini
```

If you don't want to pass each file explicitly, you can make use of glob-expansion in your shell:

```console
lint-imports path/to/*.ini
```

For more information about how multiple contracts work,
see [the guidance on configuring with multiple files](configure.md#using-more-than-one-configuration-file).

#### Checking only certain contracts

```console
lint-imports --contract some-contract --contract another-contract
```

If you're using more than one configuration file and the same id appears in more than one of them, include the
filename (relative to the current working directory) to say which one you mean:

```console
lint-imports contracts/*.ini --contract=contracts/blue.ini:some-contract
```

#### Customizing cache behavior

Using a different cache directory, or disabling caching

```console
lint-imports --cache-dir path/to/cache

lint-imports --no-cache
```

#### Showing timings

```console
lint-imports --show-timings
```

#### Warning about slow contracts

```console
lint-imports --warn-slower-than 5
```

#### Verbose mode

```console
lint-imports --verbose
```

#### Debug mode

Run in debug mode, showing full stack traces:

```console
lint-imports --debug
```

### Running using pre-commit

It is possible to run Import Linter as a [pre-commit](https://pre-commit.com) hook.
Because Import Linter needs access to the packages it analyzes on Python's import path, the
recommended setup installs `import-linter` in your project's virtual environment (for example as a
dev dependency) and runs it with `language: system`.

If you run `pre-commit` from within an activated virtual environment, you can use either a local
hook or the hook defined in this repository's `.pre-commit-hooks.yaml` (which also uses
`language: system` and `pass_filenames: false`):

```yaml
repos:
- repo: local
  hooks:
  - id: lint_imports
    name: "Lint imports"
    entry: "lint-imports"  # Adapt with custom arguments, if need be.
    language: system
    pass_filenames: false
```

Or using the upstream hook (replacing `<import linter version>` with the version tag of Import
Linter you wish to use):

```yaml
- repo: https://github.com/import-linter/import-linter
  rev: <import linter version>
  hooks:
  - id: import-linter
```

Both configurations expect `import-linter` (along with the packages under `root_package`) to
already be installed in your environment. If you run `git commit` outside an activated virtual
environment, prefix `entry` with your environment runner (for example `uv run lint-imports` or
`poetry run lint-imports`).

If you want `pre-commit` to install Import Linter in its own isolated environment instead, override
`language: python` on the upstream hook:

```yaml
- repo: https://github.com/import-linter/import-linter
  rev: <import linter version>
  hooks:
  - id: import-linter
    language: python
```

With `language: python`, `pre-commit` runs inside an isolated virtual environment that does not
include your project's dependencies or an editable install of your package. Your `root_package`
must still be importable from the current working directory (or added via
`additional_dependencies`), so `language: system` is usually the better fit for `src/` layouts
and `uv` or `poetry` projects.
