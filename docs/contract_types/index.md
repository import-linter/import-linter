# Contract types

Import Linter provides several contract types:

<div class="flowcard" markdown>
:material-block-helper:{ .lg .middle } __Forbidden__

---

Prevent one set of modules being imported by another.

[:octicons-arrow-right-24: Read more](forbidden.md)
</div>

<div class="flowcard" markdown>
:material-folder-arrow-left:{ .lg .middle } __Protected__

---

Prevent modules from being directly imported, except by modules in an allow-list.

[:octicons-arrow-right-24: Read more](protected.md)
</div>

<div class="flowcard" markdown>
:material-layers-triple:{ .lg .middle } __Layers__

---

Enforce a 'layered architecture'.

[:octicons-arrow-right-24: Read more](layers.md)
</div>

<div class="flowcard" markdown>
:fontawesome-solid-grid-horizontal:{ .lg .middle } __Independence__

---

Prevent a set of modules depending on each other.

[:octicons-arrow-right-24: Read more](independence.md)  
</div>

<div class="flowcard" markdown>
:material-lock-outline:{ .lg .middle } __Private modules__

---

Prevent modules whose names begin with an underscore from being imported from outside their parent package.

[:octicons-arrow-right-24: Read more](private_modules.md)
</div>

<div class="flowcard" markdown>
:material-graph-outline:{ .lg .middle } __Acyclic siblings__

---

Forbid dependency cycles between siblings.

[:octicons-arrow-right-24: Read more](acyclic_siblings.md)
</div>

## Custom contract types

If none of the built in contract types meets your needs, you can define a custom contract type: see
[Custom Contract Types](../custom_contract_types.md).

## Options used by multiple contracts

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
      <td><code>ignored_imports</code></td>
      <td>No</td>
      <td>A list of imports, each in the form <code>mypackage.foo.importer -> mypackage.bar.imported</code>.
      These imports will be ignored: if the import would cause a contract to be broken, adding it to the list will cause
      the contract to be kept instead.
    <br><br>
    Supports <a href="#wildcards">wildcards</a>.
    <br><br>
    In Import Linter 2.17 and below, this was called <code>ignore_imports</code>. That name still works, but is
    deprecated and produces a warning.</td>
    </tr>
    <tr>
      <td><code>unmatched_ignored_imports_alerting</code></td>
      <td>No</td>
      <td>The alerting level for handling expressions supplied in <code>ignored_imports</code> that do not match any
      imports in the graph. Choices are:
      <ul>
        <li><code>error</code>: Error if there are any unmatched expressions (default).</li>
        <li><code>warn</code>: Print a warning for each unmatched expression.</li>
        <li><code>none</code>: Do not alert.</li>
      </ul>
      In Import Linter 2.17 and below, this was called <code>unmatched_ignore_imports_alerting</code>. That name
      still works, but is deprecated and produces a warning.</td>
    </tr>
    <tr>
      <td><code>broken_contract_guidance</code></td>
      <td>No</td>
      <td>A message for Import Linter to display when the contract is broken, below the built-in message. See the
      example below.</td>
    </tr>
  </tbody>
</table>

### Example of broken contract guidance

=== "INI"
    ```ini
    [importlinter:contract:no-legacy-colors]
    name = Colors should not use the legacy numbers API
    type = forbidden
    source_modules =
        mypackage.colors
    forbidden_modules =
        mypackage.legacy.numbers
    broken_contract_guidance =
        Use mypackage.numbers instead - it's the supported top-level interface.
        Migration guide: https://docs.example.com/numbers-migration
    ```

=== "pyproject.toml"
    ```toml
    [[tool.importlinter.contracts]]
    name = "Colors should not use the legacy numbers API"
    type = "forbidden"
    source_modules = ["mypackage.colors"]
    forbidden_modules = ["mypackage.legacy.numbers"]
    broken_contract_guidance = """
    Use mypackage.numbers instead - it's the supported top-level interface.
    Migration guide: https://docs.example.com/numbers-migration
    """
    ```

=== "importlinter.toml"
    ```toml
    [[contracts]]
    name = "Colors should not use the legacy numbers API"
    type = "forbidden"
    source_modules = ["mypackage.colors"]
    forbidden_modules = ["mypackage.legacy.numbers"]
    broken_contract_guidance = """
    Use mypackage.numbers instead - it's the supported top-level interface.
    Migration guide: https://docs.example.com/numbers-migration
    """
    ```

## Wildcards

Many contract fields refer to sets of modules - some (but not all) of these support wildcards.

`*` stands in for a module name, without including subpackages. `**` includes subpackages too.

Examples:

- `mypackage.*`: matches `mypackage.foo` but not `mypackage.foo.bar`.
- `mypackage.*.baz`: matches `mypackage.foo.baz` but not `mypackage.foo.bar.baz`.
- `mypackage.*.*`: matches `mypackage.foo.bar` and `mypackage.foobar.baz`.
- `mypackage.**`: matches `mypackage.foo.bar` and `mypackage.foo.bar.baz`.
- `mypackage.**.qux`: matches `mypackage.foo.bar.qux` and `mypackage.foo.bar.baz.qux`.
- `mypackage.foo*`: not a valid expression. (The wildcard must replace a whole module name.)
