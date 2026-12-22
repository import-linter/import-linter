# Contributing

We welcome contributions to Import Linter.

## Bug reports

When [reporting a bug](https://github.com/import-linter/import-linter/issues) please include:

* Your operating system name and version.
* Any details about your local setup that might be helpful in troubleshooting.
* Detailed steps to reproduce the bug.

## Feature requests and feedback

The best way to send feedback is to file an issue at https://github.com/import-linter/import-linter/issues.

If you are proposing a feature:

* Explain in detail how it would work.
* Keep the scope as narrow as possible.
* Remember that this is a volunteer-driven project.

## Submitting pull requests

Before spending time working on a pull request,
we recommend filing a GitHub issue and engaging with the [project maintainers](authors.md#maintainers)
to align on the direction you're planning to take.

This doesn't apply to trivial pull requests such as spelling corrections.

We welcome pull requests that solve real problems faced by developers.
Please don't submit work that fixes hypothetical problems,
as it diverts our attention from what's important.

### Checklist

Before requesting review:

1. Include passing tests (run `just test-all`).
2. Update documentation when there's new API, functionality etc.
3. Add a note to `docs/release_notes.md` about the changes.
4. Add yourself to `docs/authors.md` (in alphabetical order).
5. In the PR description, describe the real world problem this solves for you.

## Development

### System prerequisites

Make sure these are installed first.

- [git](https://github.com/git-guides/install-git)
- [uv](https://docs.astral.sh/uv/#installation)
- [just](https://just.systems/man/en/packages.html)

### Setup

You don't need to activate or manage a virtual environment - this is taken care in the background of by `uv`.

1. Fork [import-linter](https://github.com/import-linter/import-linter)
   (look for the "Fork" button).
2. Clone your fork locally:

    ```console
    git clone git@github.com:your_name_here/import-linter.git
    ```

3. Change into the directory you just cloned:

    ```console
    cd import-linter
    ```

4. Set up pre-commit. (Optional, but recommended.):

    ```console
    just install-precommit
    ```

You will now be able to run commands prefixed with `just`, providing you're in the Import Linter directory.
To see available commands, run `just`.

### Formatting code

```console
just format
```

### Running linters

```console
just lint
```

### Running tests

The easiest way to run tests during development is:

```console
just test
```

This will run tests using just the latest supported Python version.

You can also pass a specific Python version, e.g. `just test 3.13`.

#### Running a subset of tests
To run a subset of tests, use `uv run pytest` to invoke pytest directly, e.g.:

 ```console
 uv run pytest tests/unit/contracts
 ```

!!! warning "Avoid running pytest directly on `tests/functional/test_cli_without_ui_dependencies.py`"

    If you invoke `pytest` on `tests/functional/test_cli_without_ui_dependencies.py` it will fail.

    These tests are only designed to be run in an environment where the `ui` extras are not installed.
    
    If you want to exclude these tests from a pytest run, use `-m "not no_ui_deps_installed"`. For example:

    ```console
    uv run pytest -m "not no_ui_deps_installed" tests/functional
    ```

#### Running tests under all supported Python versions

You can run all the tests under all supported Python versions with `just test-all`.

This gives a more complete
picture of whether the changes are compatible with all supported versions. Additionally, it will run tests under the
*lowest* versions of dependencies specified in `pyproject.toml`, with the lowest supported Python version. 

### Running benchmarks

The benchmarks are in `tests/benchmarking`. They check contracts against a fake graph, so they don't depend on a real
package. When you run the tests normally, each benchmark is run once without being timed, to check that it still
works. To time them:

```console
just benchmark-local
```

This saves the results, so running it again shows how they compare with the earlier runs.

### Before you push

It's a good idea to run `just check` before getting a review. This will run linters, docs build and tests under
every supported Python version.

### Building documentation

To view docs locally: 

```console
just serve-docs
```

Or, if you just want to build them:

```console
just build-docs
```

## Supported Python versions

The set of supported Python versions is driven by the
`Programming Language :: Python :: 3.X` classifiers in `pyproject.toml`. `noxfile.py` reads these (via
`nox.project.python_versions`) to decide which versions to test under, so CI and `just test-all` pick up
changes automatically. The lower bound is also declared once in `requires-python`, which ruff uses to infer
its target version.

### Supporting a new Python version

1. Add a `"Programming Language :: Python :: 3.X"` classifier for the new version in `pyproject.toml`.
2. Update the default in the `test` recipe in `justfile` (e.g. `test python="3.15"`) to the new version, so
   that `just test` runs under the latest supported version.
3. Add a note to `docs/release_notes.md` in the form "Officially support Python 3.x."

### Dropping support for an old Python version

1. In `pyproject.toml`:

     - Bump `requires-python` in `pyproject.toml` to the new lowest version (e.g. `">=3.11"` → `">=3.12"`).
     - Remove the `"Programming Language :: Python :: 3.X"` classifier for the dropped version.
     - Update `python_version` under `[tool.mypy]` to the new lowest version. (Unlike ruff, mypy has no
       inference from `requires-python`, so this must be set explicitly.)
     - Remove any dependencies carrying a `python_version < '3.x'` marker for the old version.

2. Across the code base, remove any redundant `sys.version_info` checks that reference the unsupported Python version.
3. Run `just upgrade-python 312` (pass the new lowest version, without the dot).
   This will modernize the code for the new floor.
4. Run `just test-all`.
5. Run `uv lock`.
6. Add a note to `docs/release_notes.md` in the form "Drop support for Python 3.x."

## Releasing to Pypi

(Only maintainers can do this.)

1. Choose a new version number (based on [semver](https://semver.org/)).
2. `git switch main && git pull origin main`
3. `git switch -c release-v{new version number}`
4. Update `docs/release_notes.md` with the new version number.
5. Update the `__version__` variable in `src/importlinter/__init__.py` with the new version number.
6. Update `project.version` in `pyproject.toml` with the new version number.
7. ``uv lock`` to sync ``uv.lock`` with the new version.
8. `git commit -am "Release v{new version number}"`
9. `git push -u origin release-v{new version number}`, then open a pull request against `main`.
10. Wait for tests to pass on CI, then merge the pull request.
11. `git switch main && git pull origin main`, and check that `HEAD` is the merged release commit.
12. `git tag v{new version number}`
13. `git push --tags`
14. This should kickstart the GitHub `release` workflow, which builds the distributions and then releases
    the project to PyPI.
15. The `publish` job runs in the `pypi` GitHub environment, which requires approval from a reviewer.
    Open the workflow run on GitHub, click "Review deployments", tick `pypi` and approve. Once approved,
    check that the new version appears on [PyPI](https://pypi.org/project/import-linter/).
