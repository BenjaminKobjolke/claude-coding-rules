# claude-coding-rules

Versioned coding rules for Claude Code, packaged as an installable plugin.

Languages: PHP, Python, JavaScript/TypeScript (Bun CLI, pnpm workspaces, webpack browser widgets and unbundled browser scripts), C#, C++, Rust, Flutter/Dart, Svelte, SCSS (Dart Sass and scssphp), Arduino, AutoHotkey, Unity C#, Electron, WordPress (PHP and browser JavaScript).
Project types: REST API, Frontend SPA, Server-rendered PHP frontend, PHP web framework library ([setup guide](plugins/coding-rules/rules/php_setup_files/WEB_FRAMEWORK.md)), Landing-page content repo, API contract repo, Windows command-line helper collection, and docs and agent skills repositories ([standalone Python helper setup guide](plugins/coding-rules/rules/python_setup_files/STANDALONE_SCRIPTS.md)). Plus common rules that apply to every language.

## Install

```
/plugin marketplace add BenjaminKobjolke/claude-coding-rules
/plugin install coding-rules@claude-coding-rules
```

Works on Windows, macOS and Linux. Needs Python 3 on PATH (`python3` on macOS and Linux;
`python` or `py` on Windows).

For developing the plugin from a local clone, see [DEBUG.md](DEBUG.md).

## Skills

| Skill | What it does |
|-------|--------------|
| `/coding-rules:apply` | Writes the applicable rules into `CODING_RULES.md` and generated `CODING_RULES_PLAN.md`, `CODING_RULES_REVIEW.md` and `CODING_RULES_CODE.md`, puts a versioned pointer block into `CLAUDE.md`, and installs a plan-acceptance hook that reminds Claude to read the rules. Rule blocks carry a `# Version`; re-running updates only stale blocks and migrates legacy inlined `CLAUDE.md` rules. |
| `/coding-rules:update-all` | Scans configured folders and refreshes every project whose coding-rules manifest is behind the plugin. |
| `/coding-rules:new-project` | Asks whether a template project exists before a new project is created, copies it, and remembers the chosen template per project type (`templates` in `~/.coding-rules/settings.json`) to suggest it next time. |
| `/coding-rules:enforce` | Audits your actual codebase against the rules and reports violations — no auto-fixing. |
| `/coding-rules:hooks` | `on` / `off` / `status` for the reminder hooks in the current project. Toggles via a flag file — no settings.json edits, no session restart needed. |
| `/coding-rules:sync-codex` | Installs the skills into OpenAI Codex (`~/.codex/skills/`) so the same rules work there. |

## Update all projects

Copy `plugins/coding-rules/settings.example.json` to `~/.coding-rules/settings.json`, set the
folders to scan (the example shows Windows paths such as `D:\GIT`; on macOS use paths such as
`/Users/<you>/GitHub`), then run `/coding-rules:update-all`. Use `--dry-run` with the underlying
`update_all.py` script to list updates without changing projects. Repositories already current
are left untouched; conflicts are reported for a manual `/coding-rules:apply` run.
For scripted use, such as the nightly watcher, pass repeatable `--project <path>` options and
`--json` to select projects and read a machine-readable report.

## Using with OpenAI Codex

Codex has no plugin marketplace — skills are folders in `~/.codex/skills/`. Either run
`/coding-rules:sync-codex` from Claude Code, or clone this repo and run:

```bash
python3 plugins/coding-rules/skills/sync-codex/sync_skills.py      # Codex: ~/.codex/skills
python3 plugins/coding-rules/skills/sync-codex/sync_skills.py pi   # pi: ~/.pi/agent/skills
```

(On Windows use `python` or `py`.) This installs `coding-rules-apply` and `coding-rules-enforce` as Codex skills with the
rule files bundled. Re-run after updating the repo. Details: [docs/CODEX.md](docs/CODEX.md).

## Optional addons

- **graphify knowledge graph** -- scoped, directed AST graph of the code dir; the agent
  queries it before grepping and refreshes it after each change with a seconds-long CLI
  call. Opt-in per project during `/coding-rules:apply`. Details: [docs/GRAPHIFY.md](docs/GRAPHIFY.md).

## Structure

- `plugins/coding-rules/rules/` — the rule files (`COMMON_RULES.md`, `IMPLEMENTATION_FLOW.md`, `*_RULES.md`, `project_type/`, `implementation_flow_addons/`)
- `plugins/coding-rules/rules/*_setup_files/` — batch scripts and config templates the rules reference
- `plugins/coding-rules/skills/` — the `apply` and `enforce` skills

## Why a separate CODING_RULES.md?

Rules are copied (not `@import`-linked) so each project pins the exact rule text it was built against. The `# Version` block per rule file lets `/coding-rules:apply` upgrade stale blocks deliberately instead of rules changing under a project silently.

The generated plan, review and code files filter those same versioned blocks by heading markers, while the complete `CODING_RULES.md` remains available for work without step-specific instructions.

They live in `CODING_RULES.md` instead of `CLAUDE.md` so the ~1,000–1,800 lines of rules are not in context every turn. `CLAUDE.md` carries only a small versioned pointer block that mandates reading `CODING_RULES.md` before any code work. The pointer is deliberately **not** an `@import` — Claude Code auto-expands imports into context, which would defeat the point.

To make the read near-guaranteed, the plugin ships reminder hooks (`plugins/coding-rules/hooks/`): a `PostToolUse` hook on `ExitPlanMode` re-injects the read instruction the moment a plan is accepted, and a `PreToolUse` hook on `Edit|Write` does the same on the first code edit of any session (tracked by a per-session marker file, silent for later edits). They are registered by the plugin, not copied into each project, so they work from any working directory; the script stays silent in projects without a `CODING_RULES.md` and while `.claude/hooks/coding-rules-reminder.off` exists (`/coding-rules:hooks off`).

## License

MIT
