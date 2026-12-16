## Forbidden

*Type name:* `forbidden`

Forbidden contracts check that one set of modules is not imported by another set of modules.

By default, descendants of each module will be checked - so if `foo.one` is forbidden from importing `foo.two`, then
`foo.one.blue` will be forbidden from importing `foo.two.green`. Indirect imports will also be checked. This
descendant behaviour can be changed by setting `as_packages` to `False`: in that case, only explicitly listed modules will be
checked, not their descendants.

External packages may also be forbidden.  (Be sure to [configure Import Linter to include external packages](../get_started/configure.md#top-level-configuration)).

There are special rules that apply [when source and forbidden packages overlap](#overlapping-packages).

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
    <tr>
      <td><code>allowed_imports</code></td>
      <td>No</td>
      <td>A list of imports that are exceptions to the rule, each in the form <code>foo.importer -> bar.imported</code>.
        These imports are ignored in exactly the same way as <code>ignored_imports</code>, except they indicate
        imports that are part of the design rather than technical debt.
        <br><br>
        To capture problematic imports, use <code>ignored_imports</code> instead. 
        <br><br>
        Supports <a href="index.md#wildcards">wildcards</a>. Expressions that don't match any imports are ignored.
      <br><br>
      <code>allowed_imports</code> and <code>ignored_imports</code> are assessed independently: an import that matches
      both is still counted as an ignored import.
      <br><br>
      </td>
    </tr>
    <tr>
      <td><code>ignored_imports</code></td>
      <td>No</td>
      <td>See <a href="index.md#options-used-by-multiple-contracts">shared options</a>.</td>
    </tr>
    <tr>
      <td><code>unmatched_ignored_imports_alerting</code></td>
      <td>No</td>
      <td>See <a href="index.md#options-used-by-multiple-contracts">shared options</a>. Does not apply to
      <code>allowed_imports</code>.</td>
    </tr>
    <tr>
      <td><code>broken_contract_guidance</code></td>
      <td>No</td>
      <td>See <a href="index.md#options-used-by-multiple-contracts">shared options</a>.</td>
    </tr>
    <tr>
      <td><code>ignore_imports</code></td>
      <td>No</td>
      <td>Deprecated: use <code>ignored_imports</code> instead. See <a href="index.md#options-used-by-multiple-contracts">shared options</a>.</td>
    </tr>
    <tr>
      <td><code>unmatched_ignore_imports_alerting</code></td>
      <td>No</td>
      <td>Deprecated: use <code>unmatched_ignored_imports_alerting</code> instead. See <a href="index.md#options-used-by-multiple-contracts">shared options</a>.</td>
    </tr>
  </tbody>
</table>

### Example contracts

Here's a relatively simple contract that includes multiple source and forbidden modules:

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
    ```

#### Allowed and ignored imports

Imports can be excluded from the checks by listing them in `allowed_imports` or `ignored_imports`.

Use `allowed_imports` for imports that are part of the intended design, and `ignored_imports` for known
violations that you intend to fix later. While these have an identical effect on whether a contract passes or fails,
they allow you to differentiate between design choices and technical debt.  

!!! warning "Unmatched import expressions"

    If an import expression doesn't match any imports, the behavior depends on which option it's in:
     
    - `ignored_imports`: the linter will error. This behavior can be changed using `unmatched_ignored_imports_alerting`.
    - `allowed_imports`: no warning or error will be output. This behavior can't be changed.
    
    If you want to troubleshoot if expressions are being matched, run the linter in [verbose mode](../get_started/run.md#verbose-mode).

=== "INI"

    ```ini hl_lines="13-16"
    [importlinter]
    root_packages =
        blue
        green

    [importlinter:contract:my-forbidden-contract]
    name = My forbidden contract
    type = forbidden
    source_modules =
      blue
    forbidden_modules =
      green
    allowed_imports =
      blue.** -> green.api
    ignored_imports =
      blue.bad -> green.**
    ```

=== "pyproject.toml"

    ```toml hl_lines="16-21"
    [tool.importlinter]
    root_packages = [
        "blue",
        "green",
    ]

    [[tool.importlinter.contracts]]
    name = "My forbidden contract"
    type = "forbidden"
    source_modules = [
        "blue",
    ]
    forbidden_modules = [
        "green",
    ]
    allowed_imports = [
        "blue.** -> green.api",
    ]
    ignored_imports = [
        "blue.bad -> green.**",
    ]
    ```

=== "importlinter.toml"

    ```toml hl_lines="15-20"
    root_packages = [
        "blue",
        "green",
    ]

    [[contracts]]
    name = "My forbidden contract"
    type = "forbidden"
    source_modules = [
        "blue",
    ]
    forbidden_modules = [
        "green",
    ]
    allowed_imports = [
        "blue.** -> green.api",
    ]
    ignored_imports = [
        "blue.bad -> green.**",
    ]
    ```

The number of imports that match the expressions in `ignored_imports` will be printed alongside the
contract check when you run the linter, for example:

```text
My forbidden contract KEPT (8 ignored imports)
```

#### Forbidding imports of external packages

As long as `include_external_packages` is true, you can forbid imports of external packages too.

=== "INI"

    ```ini hl_lines="3 13 14"
    [importlinter]
    root_package = foo
    include_external_packages = true
    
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
    ```

=== "pyproject.toml"

    ```toml hl_lines="3 14 15"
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
    ```

=== "importlinter.toml"

    ```toml hl_lines="2 13 14"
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
    ```

#### Packages that overlap

You can specify `source_modules` that contain `forbidden_modules`, and vice versa.
These are subject to special rules relating to [overlapping packages](#overlapping-packages).

This contract prevents imports of `foo.one` from anywhere within `foo`, except `foo.one`:

=== "INI"

    ```ini
    [importlinter:contract:overlapping-contract]
    name = Overlapping contract
    type = forbidden
    source_modules =
        foo
    forbidden_modules =
        foo.one
    ```

=== "pyproject.toml"

    ```toml
    [[tool.importlinter.contracts]]
    name = "Overlapping contract"
    type = "forbidden"
    source_modules = [
        "foo",
    ]
    forbidden_modules = [
        "foo.one",
    ]
    ```

=== "importlinter.toml"

    ```toml
    [[contracts]]
    name = "Overlapping contract"
    type = "forbidden"
    source_modules = [
        "foo",
    ]
    forbidden_modules = [
        "foo.one",
    ]
    ```

The next contract has the overlap in the opposite direction: the source module is a subpackage of the forbidden one.
Here, `foo.one` won't be allowed to import anything from `foo` except from `foo.one`.

=== "INI"

    ```ini
    [importlinter:contract:overlapping-contract]
    name = Overlapping contract
    type = forbidden
    source_modules =
        foo.one
    forbidden_modules =
        foo
    ```

=== "pyproject.toml"

    ```toml
    [[tool.importlinter.contracts]]
    name = "Overlapping contract"
    type = "forbidden"
    source_modules = [
        "foo.one",
    ]
    forbidden_modules = [
        "foo",
    ]
    ```

=== "importlinter.toml"

    ```toml
    [[contracts]]
    name = "Overlapping contract"
    type = "forbidden"
    source_modules = [
        "foo.one",
    ]
    forbidden_modules = [
        "foo",
    ]
    ```

#### Wildcards in `source_modules` and `forbidden_modules`

Source and forbidden modules may be specified using [wildcards](index.md#wildcards).
These will be expanded as if the matching modules were hard-coded into the contract.

For example, this contract prevents `foo.one` from importing anything from its siblings.
(The fact that `foo.*` also matches `foo.one` isn't a problem, due to the rules
about [overlapping packages](#overlapping-packages).)

=== "INI"

    ```ini
    [importlinter:contract:forbidden-siblings]
    name = Forbidden siblings contract
    type = forbidden
    source_modules =
      foo.one
    forbidden_modules =
      foo.*
    ```

=== "pyproject.toml"

    ```toml
    [[tool.importlinter.contracts]]
    name = "Forbidden siblings contract"
    type = "forbidden"
    source_modules = [
      "foo.one",
    ]
    forbidden_modules = [
      "foo.*",
    ]
    ```

=== "importlinter.toml"

    ```toml
    [[contracts]]
    name = "Forbidden siblings contract"
    type = "forbidden"
    source_modules = [
      "foo.one",
    ]
    forbidden_modules = [
      "foo.*",
    ]
    ```

This next contract uses `**` in the middle of a module expression, to match a module at any depth.
It prevents any `models` module within `foo` from importing any `views` module.

=== "INI"

    ```ini
    [importlinter:contract:models-dont-import-views]
    name = Models don't import views
    type = forbidden
    source_modules =
      foo.**.models
    forbidden_modules =
      foo.**.views
    ```

=== "pyproject.toml"

    ```toml
    [[tool.importlinter.contracts]]
    name = "Models don't import views"
    type = "forbidden"
    source_modules = [
      "foo.**.models",
    ]
    forbidden_modules = [
      "foo.**.views",
    ]
    ```

=== "importlinter.toml"

    ```toml
    [[contracts]]
    name = "Models don't import views"
    type = "forbidden"
    source_modules = [
      "foo.**.models",
    ]
    forbidden_modules = [
      "foo.**.views",
    ]
    ```

!!! warning "Avoid ending module expressions with `.**`"

    Unless `as_packages` is false, it's probably a mistake to _end_ a module expression with `.**`.
    By default, each module already includes its descendants, so `foo.**` adds nothing that `foo`
    doesn't already cover. And if the matched source and forbidden modules [overlap](#overlapping-packages),
    the contract will forbid imports that you probably want to allow.  

    Instead, use `foo` (to include `foo` itself) or `foo.*`.

## Overlapping packages

When checking the imports between a source package and a forbidden package,
if one of them is contained within the other,
**imports within the contained package are allowed**. Any other imports between them are checked
as usual.

This only applies to packages, so the `as_packages` option must be true (the default) for it to
happen. Whatever the value of `as_packages`, a module that is both a source and a forbidden module is
not checked against itself.

### Example

In this example, `blue.one` is contained within `blue`, and `green.one` is contained within `green`.
Note the overlaps are in different directions: the overlap of `blue.one` is a forbidden module,
whereas the overlap of `green.one` is a source module. Whichever it is, the rules are the same.

=== "INI"

    ```ini hl_lines="5 6 8 9"
    [importlinter:contract:overlapping-contract]
    name = Overlapping contract
    type = forbidden
    source_modules =
        blue
        green.one
    forbidden_modules =
        green
        blue.one
    ```

=== "pyproject.toml"

    ```toml hl_lines="5 6 9 10"
    [[tool.importlinter.contracts]]
    name = "Overlapping contract"
    type = "forbidden"
    source_modules = [
        "blue",
        "green.one",
    ]
    forbidden_modules = [
        "green",
        "blue.one",
    ]
    ```

=== "importlinter.toml"

    ```toml hl_lines="5 6 9 10"
    [[contracts]]
    name = "Overlapping contract"
    type = "forbidden"
    source_modules = [
        "blue",
        "green.one",
    ]
    forbidden_modules = [
        "green",
        "blue.one",
    ]
    ```

Here's how different imports will be checked:

<table>
  <thead>
    <tr>
      <th>Importer</th>
      <th>Imported</th>
      <th>Allowed?</th>
      <th>Notes</th>
    </tr>
  </thead>
  <tbody>
    <tr>
        <td><code>blue.one.alpha</code></td>
        <td><code>blue.one.beta</code></td>
        <td>Yes</td>
        <td>The import takes place <em>within</em> the overlapping package (<code>blue.one</code>).</td>
    </tr>
    <tr>
        <td><code>green.one.alpha</code></td>
        <td><code>green.one.beta</code></td>
        <td>Yes</td>
        <td>The import takes place <em>within</em> the overlapping package (<code>green.one</code>).</td>
    </tr>
    <tr>
        <td><code>blue.two.alpha</code></td>
        <td><code>blue.one.beta</code></td>
        <td>No</td>
        <td>The import involves a module that is outside the overlapping package (<code>blue.two.alpha</code> is outside <code>blue.one</code>).</td>
    </tr>
    <tr>
        <td><code>green.one.alpha</code></td>
        <td><code>green.two.beta</code></td>
        <td>No</td>
        <td>The import involves a module that is outside the overlapping package (<code>green.two.beta</code> is outside <code>green.one</code>).</td>
    </tr>
    <tr>
        <td><code>green.one.alpha</code></td>
        <td><code>blue.one.beta</code></td>
        <td>No</td>
        <td>There's no overlap between a source and a forbidden module that applies here.</td>
    </tr>
  </tbody>
</table>
