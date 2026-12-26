# Version
1

Increase this version number whenever this rule file changes.

# Standalone Python Script Setup

Read this guide when applying `python/STANDALONE_SCRIPTS.md`. Keep the guide out of `--rules`.
Use the existing script layout and uv. Leave packaged Python setup templates unused for
standalone helpers.

## Run a helper

From the documented working directory, pass an inline-metadata script directly to uv.
Its `requires-python` and `dependencies` select the runtime and environment. Preserve both
fields, including any upper bound, and leave the script beside its sibling modules.

```bash
uv run --script .claude/skills/graphic-run/run_overlay.py
```

For a standard-library-only script without inline metadata, skip project discovery. Supply
a Python request matching the supported versions documented for that script. This example
uses the same range as the inline-metadata example.

```bash
uv run --no-project --isolated --python ">=3.11,<3.13" --script .claude/skills/graphic-run/place_in_concat.py
```

Python adds the entry script's directory to the import path on direct execution. If a
test imports that entry script, make its sibling modules visible to the test runner.

## Check one helper in isolation

The examples assume an existing helper with `requires-python = ">=3.11,<3.13"` and
`dependencies = ["pillow>=10,<12"]`. Substitute the target's actual declared versions and
check files. Check syntax at the lowest supported Python version and exercise runtime-sensitive
tests on each supported minor version. When the metadata is absent, use the documented range.

```bash
uv run --no-project --isolated --python 3.11 python -m py_compile .claude/skills/graphic-run/run_overlay.py
uv run --no-project --isolated --python 3.11 --with ruff ruff check --target-version py311 .claude/skills/graphic-run
uv run --no-project --isolated --python 3.11 --with mypy --with "pillow>=10,<12" mypy --python-version 3.11 .claude/skills/graphic-run
uv run --no-project --isolated --python 3.11 --with pytest --with "pillow>=10,<12" python -m pytest -v -o pythonpath=.claude/skills/graphic-run tests/test_run_overlay.py
```

The test command imports the script in the test runner's environment. Importing it does
not activate its inline metadata. Supply each imported script dependency with a matching
`--with` requirement for import-based tests and checks that resolve imports. Omit those
requirements for standard-library-only helpers. Keep tool constraints in the documented
check command when the project pins them. Use a separate bounded subprocess with temporary
inputs to check the direct invocation and uv's metadata-driven setup end to end.

For uv behavior, see [Running scripts](https://docs.astral.sh/uv/guides/scripts/) and the
[`uv run` reference](https://docs.astral.sh/uv/reference/cli/#uv-run).

## Migrate an existing rules installation

1. Inspect `CODING_RULES.md`, `IMPLEMENTATION_FLOW.md`, `CLAUDE.md` and `coding-rules.json`.
   Keep the common and flow blocks, the current delegation, accepted addons and unrelated
   language rules that still apply. An installation with just common and flow rules can
   proceed directly to reapplication.
2. If the root used `PYTHON_RULES.md` for standalone helpers, move project-specific content
   from superseded blocks into a top-level user-authored section such as `# Project Notes`
   after the last managed block. Include local instructions and deviations inside tailored
   sections, documented command and path conventions, and runtime restrictions. Preserve
   existing project notes and script metadata.
3. Remove the superseded Python application blocks from `CODING_RULES.md` and their matching
   keys from the `rules` map in `coding-rules.json`. This includes the packaged Python base
   and any application-specific rules that no longer apply to this scope. The requested
   selection alone does not remove installed blocks. Keep copied tools and other project
   files. Review independently packaged subprojects in their own scope.
4. Reapply the explicit selection in the [project-type overview](../PROJECT_TYPES.md) with
   `--delegation keep`, including existing applicable extras. The apply runner regenerates
   the plan, review and code files from the managed rules. Check all outputs and confirm
   the superseded blocks and keys stay absent on a second apply.

If a migration leaves an unresolved decision for a person, stop with `OUTCOME: blocked` and
name the exact unresolved item in `BLOCKER:` immediately above it.
