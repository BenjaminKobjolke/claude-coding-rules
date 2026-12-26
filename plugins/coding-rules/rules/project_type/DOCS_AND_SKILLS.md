# Version
1

Increase this version number whenever this rule file changes.

# Docs and Skills Rules

## Scope

Use these rules when the repository primarily publishes documentation or agent skills. It may
include standalone helpers invoked by those skills. Pair it with `python/STANDALONE_SCRIPTS.md`
when the helpers use Python. An independently packaged subproject keeps the rules for its own
language, packaging and runtime.

Do not add an application package, install/update/start scripts, or server or UI scaffolding
solely to support these skills. Existing tools stay available to the workflows that use them.

## Skill contracts

Document each skill's prerequisites, accepted inputs, invocation (including the working
directory when it matters), expected outputs and failure behavior. Identify what the skill and
its helpers own, where they read and write, and which actions are delegated.

When a skill calls an external connector, document the capabilities and access it needs. Keep
authentication, network operations and implementation with the connector that owns them.
Calling a connector does not require local MCP server, web service or UI rules.

## Checks for prose and helper code

For prose-only changes, review links, paths, examples and the documented workflow. The common
Integration Tests and Test Runner Scripts requirements do not require code tests or batch
runners for prose. For substantive helper changes, keep focused unit and isolated integration
coverage. A documented, repeatable isolated command can serve as the test runner for standalone
helpers in place of the common batch files. Check real inputs and outputs with temporary
fixtures and substitute external connectors. Bound subprocesses and guarantee cleanup even
when a check fails.

## Graphify scope

Graphify is opt-in. When enabled, include all first-party helper directories, including hidden
skill directories, and keep the graph code-only even when the prose changes. Prefer the actual
code directories as scan roots and filter their non-code files. When the layout requires a
broader root, filter it to first-party code before building or refreshing. See
`graphify_setup_files/SETUP.md` for layout and refresh examples.
