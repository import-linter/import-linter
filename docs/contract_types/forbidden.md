## Forbidden

*Type name:* `forbidden`

Forbidden contracts check that one set of modules is not imported by another set of modules.

By default, descendants of each module will be checked - so if `foo.one` is forbidden from importing `foo.two`, then
`foo.one.blue` will be forbidden from importing `foo.two.green`. Indirect imports will also be checked. This
descendant behaviour can be changed by setting `as_packages` to `False`: in that case, only explicitly listed modules will be
checked, not their descendants.

External packages may also be forbidden.  (Be sure to [configure Import Linter to include external packages](../get_started/configure.md#top-level-configuration)).

### Configuration options

<table>
  <thead>
    <tr>
      <th>Option</th>
      <th>Required?</th>
      <th>Description</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>source_modules</code></td>
      <td>Yes</td>
      <td>A list of modules that should not import the forbidden modules.
    <br><br>
Supports <a href="index.md#wildcards">wildcards</a>.</td>
    </tr>
    <tr>
      <td><code>forbidden_modules</code></td>
      <td>Yes</td>
      <td>A list of modules that should not be imported by the source modules. These may include
      root level external packages (i.e. <code>django</code>, but not <code>django.db.models</code>).
      If external packages are included, the top level configuration must have <code>include_external_packages = True</code>.
    <br><br>
Supports <a href="index.md#wildcards">wildcards</a>.</td>
    </tr>
    <tr>
      <td><code>ignore_imports</code></td>
      <td>No</td>
      <td>See <a href="index.md#options-used-by-multiple-contracts">shared options</a>.</td>
    </tr>
    <tr>
      <td><code>unmatched_ignore_imports_alerting</code></td>
      <td>No</td>
      <td>See <a href="index.md#options-used-by-multiple-contracts">shared options</a>.</td>
    </tr>
    <tr>
      <td><code>broken_contract_guidance</code></td>
      <td>No</td>
      <td>See <a href="index.md#options-used-by-multiple-contracts">shared options</a>.</td>
    </tr>
    <tr>
      <td><code>allow_indirect_imports</code></td>
      <td>No</td>
      <td>If <code>True</code>, allow indirect imports to forbidden modules without interpreting them
      as a reason to mark the contract broken.</td>
    </tr>
    <tr>
      <td><code>as_packages</code></td>
      <td>No</td>
      <td>Whether to treat the source and forbidden modules as packages. If <code>False</code>, each of the modules
      passed in will be treated as a module rather than a package. Default behaviour is <code>True</code> (treat modules as
      packages).</td>
    </tr>
  </tbody>
</table>

### Example contracts


=== "INI"

    ```ini
    [importlinter]
    root_package = foo
    
    [importlinter:contract:my-forbidden-contract]
    name = My forbidden contract (internal packages only)
    type = forbidden
    source_modules =
      foo.one
      foo.two
      foo.three.blue
    forbidden_modules =
      foo.four
      foo.five.green
    ignore_imports =
      foo.one.green -> foo.utils
      foo.two -> foo.four

    [importlinter:contract:forbidden-siblings]
    # This contract prevents foo.one from importing
    # anything from its siblings.
    name = Forbidden siblings contract
    type = forbidden
    source_modules =
      foo.one
    forbidden_modules =
      foo.*

    [importlinter:contract:forbidden-descendants]
    # This contract prevents foo.one from importing
    # anything from its descendants.
    name = Forbidden descendants contract
    type = forbidden
    source_modules =
      foo.one
    forbidden_modules =
      foo.one.**
    # as_packages must be false so that only foo.one itself is forbidden from importing its
    # descendants. Descendants of foo.one may still import each other.
    as_packages = false
    ```

    ```ini
    [importlinter]
    root_package = foo
    include_external_packages = True
    
    [importlinter:contract:my-forbidden-contract]
    name = My forbidden contract (internal and external packages)
    type = forbidden
    source_modules =
      foo.one
      foo.two
    forbidden_modules =
      foo.three
      django
      requests
    ignore_imports =
      foo.one.green -> sqlalchemy
    ```

=== "pyproject.toml"
    ```toml
    [tool.importlinter]
    root_package = "foo"

    [[tool.importlinter.contracts]]
    name = "My forbidden contract (internal packages only)"
    type = "forbidden"
    source_modules = [
        "foo.one",
        "foo.two",
        "foo.three.blue",
    ]
    forbidden_modules = [
        "foo.four",
        "foo.five.green",
    ]
    ignore_imports = [
        "foo.one.green -> foo.utils",
        "foo.two -> foo.four",
    ]
    
    [[tool.importlinter.contracts]]
    # This contract prevents foo.one from importing
    # anything from its siblings.
    name = "Forbidden siblings contract"
    type = "forbidden"
    source_modules = [
      "foo.one",
    ]
    forbidden_modules = [
      "foo.*",
    ]

    [[tool.importlinter.contracts]]
    # This contract prevents foo.one from importing
    # anything from its descendants.
    name = "Forbidden descendants contract"
    type = "forbidden"
    source_modules = [
      "foo.one",
    ]
    forbidden_modules = [
      "foo.one.**",
    ]
    # as_packages must be false so that only foo.one itself is forbidden from importing its
    # descendants. Descendants of foo.one may still import each other.
    as_packages = false
    ```

    ```toml
    [tool.importlinter]
    root_package = "foo"
    include_external_packages = true

    [[tool.importlinter.contracts]]
    name = "My forbidden contract (internal and external packages)"
    type = "forbidden"
    source_modules = [
        "foo.one",
        "foo.two",
    ]
    forbidden_modules = [
        "foo.three",
        "django",
        "requests",
    ]
    ignore_imports = [
        "foo.one.green -> sqlalchemy",
    ]
    ```

=== "importlinter.toml"
    ```toml
    root_package = "foo"

    [[contracts]]
    name = "My forbidden contract (internal packages only)"
    type = "forbidden"
    source_modules = [
        "foo.one",
        "foo.two",
        "foo.three.blue",
    ]
    forbidden_modules = [
        "foo.four",
        "foo.five.green",
    ]
    ignore_imports = [
        "foo.one.green -> foo.utils",
        "foo.two -> foo.four",
    ]
    
    [[contracts]]
    # This contract prevents foo.one from importing
    # anything from its siblings.
    name = "Forbidden siblings contract"
    type = "forbidden"
    source_modules = [
      "foo.one",
    ]
    forbidden_modules = [
      "foo.*",
    ]

    [[contracts]]
    # This contract prevents foo.one from importing
    # anything from its descendants.
    name = "Forbidden descendants contract"
    type = "forbidden"
    source_modules = [
      "foo.one",
    ]
    forbidden_modules = [
      "foo.one.**",
    ]
    # as_packages must be false so that only foo.one itself is forbidden from importing its
    # descendants. Descendants of foo.one may still import each other.
    as_packages = false
    ```

    ```toml
    root_package = "foo"
    include_external_packages = true

    [[contracts]]
    name = "My forbidden contract (internal and external packages)"
    type = "forbidden"
    source_modules = [
        "foo.one",
        "foo.two",
    ]
    forbidden_modules = [
        "foo.three",
        "django",
        "requests",
    ]
    ignore_imports = [
        "foo.one.green -> sqlalchemy",
    ]
    ```

## Overlapping modules

With `as_packages = True` source and forbidden modules *overlap* when one is a package containing the other
(for example `foo` and `foo.one`).

Each (source module, forbidden module) pair is checked separately.
Where they overlap, **imports within the overlap are allowed**.
Imports between the overlap and the rest of the outer package are still forbidden.

| Source module | Forbidden module | Overlap | Import | Result |
| --- | --- | --- | --- | --- |
| `foo` | `foo.one` | `foo.one` | `foo.one.green -> foo.one.blue` | Allowed: within the overlap. |
| `foo` | `foo.one` | `foo.one` | `foo.two -> foo.one.blue` | **Forbidden**: from outside the overlap. |
| `foo.one` | `foo` | `foo.one` | `foo.one.green -> foo.one.blue` | Allowed: within the overlap. |
| `foo.one` | `foo` | `foo.one` | `foo.one.blue -> foo.two` | **Forbidden**: to outside the overlap. |

### Wildcards

A wildcard is shorthand for listing the modules it matches: the contract behaves exactly as if you
had written them out by hand. Each of the resulting (source module, forbidden module) pairs is
then checked separately. This means that `foo.**` is not equivalent to `foo`.

For example, with `forbidden_modules` set to `foo.one`:

- With `source_modules` set to `foo`, `foo.one.green -> foo.one.blue` is allowed. It is within the
  overlap, `foo.one`.
- With `source_modules` set to `foo.**`, `foo.one.green -> foo.one.blue` is **forbidden**. `foo.**`
  expands to every descendant of `foo`, including `foo.one.green`, which is then a source module in
  its own right. Its overlap with `foo.one` is just `foo.one.green`, so `foo.one.blue` is outside it.

You most likely don't want the second behaviour, so use `foo` as the source module instead. If you
do need a wildcard, ignore the imports within the forbidden module: `foo.one.** -> foo.one.**`.
