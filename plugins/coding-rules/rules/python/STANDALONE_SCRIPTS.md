# Version
1

Increase this version number whenever this rule file changes.

# Standalone Python Script Rules

## Execution and dependencies

Use these rules in place of `PYTHON_RULES.md` for standalone helpers without an application
package. Preserve each entry script's inline uv metadata, declared dependency constraints,
supported Python range and documented invocation. Keep dependency-free helpers lightweight.
Preserve working sibling imports and include those modules in checks. Do not introduce a
`pyproject.toml`, project lockfile, application install, or project-level `uv sync` for these scripts.

## Entry points and paths

Make entry points safe to import. Keep argument parsing and effects behind a main guard and
give reusable logic typed inputs and return values where they clarify the contract. Validate
inputs before writing outputs. Resolve bundled resources relative to the script and resolve
caller-supplied paths according to the documented working directory or input location. Avoid
hardcoded machine paths and global import-path changes.

## Results, diagnostics and failure

Keep result data on stdout or in the documented output file. Send human-readable progress
and errors to stderr so callers can consume the result separately. Return a nonzero exit
status on failure and identify the failed operation without exposing secrets. Handle expected
failures at the entry point. For small standalone scripts, stderr diagnostics satisfy the
common logging and error-handling rules without an application logger or centralized config.
Reuse existing shared diagnostics if the helper suite already provides them.

## Isolated checks

Use a supported interpreter for syntax, lint, type and focused test checks. Keep checks
isolated from the caller's environment and run against temporary inputs with external
services replaced by substitutes. A direct invocation can exercise the inline uv environment.
Tests that import a script must supply its dependencies explicitly.

### Running checks
<!-- steps: review, code -->

Use the isolated command examples in `python_setup_files/STANDALONE_SCRIPTS.md`.
Check both the importable logic and the command contract for substantive changes. Exercise
the documented invocation with a timeout, assert stdout or file output separately from
diagnostics, cover a nonzero failure, and clean up temporary files when the check exits.
