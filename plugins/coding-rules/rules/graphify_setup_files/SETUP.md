# Version
3

Increase this version number whenever this rule file changes.

# graphify Setup (One-time)

Ask the user whether to opt into graphify before following these setup steps.

## One-time setup

1. **Install the Claude Code integration** (writes a generic graphify section into `CLAUDE.md`
   plus PreToolUse hooks that consult the graph before grep/read):
   ```
   /graphify claude install
   ```
2. **Check `.claude/settings.json` for the Windows slash bug.** On Windows the installer writes
   the hook command with backslash paths, e.g. `C:\\Users\\<you>\\.local\\bin\\graphify.EXE`.
   Claude Code runs PreToolUse hooks through Git Bash, which strips the backslashes →
   `C:Users<you>.local...` → `command not found` on every Bash/Read/Glob. Fix: open
   `.claude/settings.json` and replace the backslashes in the hook `command`(s) with forward
   slashes — `C:/Users/<you>/.local/bin/graphify.EXE` (Git Bash accepts drive paths with `/`).
   Also dedupe: the installer may write a redundant backslash `Bash` entry alongside a correct
   `Bash|Grep` one — keep exactly two entries (`Bash|Grep`, `Read|Glob`), forward slashes.
   Then confirm it runs: `"C:/Users/<you>/.local/bin/graphify.EXE" hook-guard search`.
   Note: Claude Code may permission-block edits to `.claude/settings.json` — the user may need
   to explicitly request/approve the fix. Hooks written mid-session don't load until the user
   opens `/hooks` once or restarts the session.
   (Non-Windows hosts are unaffected — skip this step.)
3. **Build the first graph — scoped and directed.** Point it at the folder that holds the
   source code. Prefer code directories, and see "Code mixed with skill documentation" below
   for filtering a root that also contains non-code files:
   ```
   /graphify <code-dir> --directed        # e.g. src/  app/  lib/  internal/
   ```
   - `<code-dir>` = the folder(s) with the code. Scoping keeps `vendor/`, `node_modules/`,
     build output, and tests out of the graph. A repo-root build drowns the signal in deps AND
     drags in non-code files (`docs/`, `*.md`, images, audio) that force the paid LLM pass — a
     scoped code-dir build stays AST-only and free (see the intro of
     `implementation_flow_addons/graphify.md`).
   - **If first-party code lives in MORE than one top-level dir (e.g. `application/` +
     `framework/`, `src/` + `lib/`), build ALL of them as one multi-path merged graph:**
     `/graphify application/ framework/ --directed`. Scoping to only one dir makes every class
     in the others invisible to every query — the graph then reports "not found" for code that
     exists, and the miss is indistinguishable from absence. (Real incident: a query for string
     sanitization helpers returned 61 irrelevant nodes because `FRK_StringHelper` lived in the
     unscanned `framework/` dir.) List the excluded siblings consciously, never by omission.
   - `--directed` is **required**. Without it the graph is undirected and total edge count blends
     incoming and outgoing — you cannot tell a healthy shared base (high fan-**in**) from a god
     class (high fan-**out**).
   - The first build must use the skill command above. The standalone CLI (`graphify extract <dir>`,
     including `--code-only`, and `graphify update` when no `graph.json` exists) has no directed
     option and writes `directed: false`. Check that `graphify-out/graph.json` has `directed: true`
     after the first build; if not, rebuild with the skill — do not hand-edit the flag because an
     undirected build has already merged edges of both directions.
   - **Scoping does not exclude vendored code committed *inside* `<code-dir>`** (e.g.
     `application/libs/`, `src/vendor/`, a bundled third-party SDK) — those aren't
     gitignored, so graphify scans them and the graph drowns in someone else's classes
     instead of yours. Check `<code-dir>` for such folders before the first build; if
     any exist, add a `.graphifyignore` there first (see "In-tree vendored code" in `implementation_flow_addons/graphify.md`).
4. **Relocate the installer section.** Remove the generic graphify section the installer
   wrote into `CLAUDE.md`. Run `/coding-rules:apply` to copy both graphify
   rule files, then pin every scan root explicitly in `CLAUDE.md` (for example,
   `This project's code directory is lib/`). Keep this setup guide out of `--rules`. See
   `implementation_flow_addons/graphify.md` for the usage rules.
5. **gitignore the output** — build artifacts + cache, never committed:
   ```
   graphify-out/
   <code-dir>/graphify-out/
   ```
6. **Copy the refresh bat.** Copy `graphify_update.bat` (in
   `implementation_flow_addons/`) into the project's `tools/` folder and set its `CODE_DIR` to the real
   code dir. It runs the no-AI live-graph refresh (see "Refreshing after a code change" in
   `IMPLEMENTATION_FLOW.md`)
   and then smoke-tests the root graph (`god-nodes` + a sample `query`). See "Manual refresh bat" in `implementation_flow_addons/graphify.md`.

## Code mixed with skill documentation

If helper code lives among skill instructions, scope the directed build to every first-party
code directory. Name hidden skill paths explicitly, for example
`/graphify .claude/skills/graphic-run tools/media --directed` when both directories hold
Python helpers. Include sibling modules alongside entry scripts and shared modules in other
roots. A flat layout may require a filtered broader root. In that case filter the broader
root before the first build and keep the same filter during refresh.

Put a `.graphifyignore` at each scan root mixed with non-code files. One filter for a
Python-only scan uses gitignore syntax to allow code and exclude known non-source trees:

```gitignore
# Traverse directories and include Python code.
*
!*/
!*.py

# Exclude third-party code and non-source trees even when they contain Python.
.git/
.venv/
__pycache__/
.pytest_cache/
.ruff_cache/
.mypy_cache/
vendor/
assets/
generated/
graphify-out/
```

Adjust the filter to the actual names and code extensions in scope. Keep Markdown,
configuration, media, generated files, environments, caches, vendored code and graph artifacts
out of the scan. Preserve code-bearing `.claude/`, `skills/` and `tools/` ancestors. Confirm
the graph contains the expected helpers and sibling modules.

Record all scan roots in `CLAUDE.md` and keep the live directed graph in the project root's
`graphify-out/graph.json`. For one root, set `CODE_DIR` in the refresh helper. For a merged
graph, adapt that helper to run one update per documented root before the smoke test. Use
an absolute path for each root and the same absolute `GRAPHIFY_OUT` for every update. From
the project root in Bash, for example:

```bash
export GRAPHIFY_OUT="$PWD/graphify-out"
graphify update "$PWD/.claude/skills/graphic-run"
graphify update "$PWD/tools/media"
```

Retain the helper's failure reporting and confirm the root graph stays directed and includes
nodes from every scan root. See "Refreshing after a code change" in
`implementation_flow_addons/graphify_flow.md` for the multi-path procedure.
