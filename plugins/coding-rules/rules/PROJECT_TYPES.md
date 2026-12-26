# Version
21

Increase this version number whenever this rule file changes.

# Project Types Overview

Project-type rule files live in the `project_type/` subfolder. They complement the language
rules (`*_RULES.md`) — when setting up a project's `CODING_RULES.md`, include the matching
project-type file in addition to `COMMON_RULES.md`, `IMPLEMENTATION_FLOW.md`, and the language rules.

Each project-type file references `COMMON_RULES.md` and the relevant language rules itself.

## REST API — `project_type/REST_API.md`

PHP REST API projects. Stack: Slim 4 (PSR-7) + Cycle ORM 2.x + MySQL/MariaDB. Authentication
uses one variant in `project_type/rest_api/`:

- `rest_api/JWT_AUTH.md` for Bearer/JWT login.
- `rest_api/API_KEY_AUTH.md` for static admin and user API keys.
- `rest_api/SESSION_AUTH.md` for PHP session login with user and machine roles and a health-only API key.

Covers project structure, route conventions (`/api/v1/`), `AbstractController` response
helpers, service/repository/presenter layers, auth + CORS middleware, `SyncTables`
auto-migration, `ApiTestCase` test infrastructure, endpoint documentation in
`docs/endpoints/`, Hoppscotch collections, and required `tools/*.bat` files.

Pair with `PHP_RULES.md` and `php/APP.md`.

## Python Web Service — `project_type/PYTHON_WEB_SERVICE.md`

FastAPI and similar ASGI services, including services that serve static browser assets or expose
a command-line integration. Covers route organization, request and response boundaries, errors,
configuration, optional authentication, static assets, CLI boundaries, and focused tests without
requiring a particular frontend build tool.

Pair with `PYTHON_RULES.md`. `DESIGN_RULES.md` applies when the service includes a user-facing
browser interface.

## Python CLI — `project_type/PYTHON_CLI.md`

Packaged Python command-line applications, watchers, and utilities with installed command entry
points or commands such as `argparse`. Pair with `PYTHON_RULES.md`; keep the existing parser.
The guidance covers import-safe entry points, one typed operation layer shared across adapters,
resource ownership, optional loopback diagnostics, and isolated tests.

| Evidence in the project | Selection |
| --- | --- |
| Python package manifest plus CLI entry points or `argparse` commands | `PYTHON_RULES.md` + `project_type/PYTHON_CLI.md` |
| Python MCP SDK FastMCP imports, explicit tool registrations, and an stdio launch path | Offer the optional `implementation_flow_addons/mcp_server_python.md` only after consent; pair it with `PYTHON_RULES.md` and the CLI type when CLI entry points also exist |
| An MCP package dependency without FastMCP registrations and stdio launch code | Does not establish an MCP server; do not offer the MCP addon on that evidence alone |
| FastAPI or another real ASGI service | Use `project_type/PYTHON_WEB_SERVICE.md`; an optional loopback stdlib diagnostics listener alone does not qualify |

For a packaged argparse watcher serving Python SDK FastMCP over stdio, the selection is
`COMMON_RULES.md`, `IMPLEMENTATION_FLOW.md`, `PYTHON_RULES.md`,
`project_type/PYTHON_CLI.md`, and, with consent,
`implementation_flow_addons/mcp_server_python.md`. A CLI-only project omits the MCP addon.
Add `implementation_flow_addons/graphify.md` and
`implementation_flow_addons/graphify_flow.md` only under graphify's separate opt-in. The Python
MCP addon is scoped to the Python MCP SDK's FastMCP stdio transport; PHP and Rust servers keep
their existing addons, and ASGI services keep the web-service type.

## Docs and Skills — `project_type/DOCS_AND_SKILLS.md`

Repositories of Markdown guidance or agent skills may include small helper scripts that
the skills invoke directly. For standalone Python helpers, select exactly:

`COMMON_RULES.md`, `IMPLEMENTATION_FLOW.md`, `project_type/DOCS_AND_SKILLS.md`, and
`python/STANDALONE_SCRIPTS.md`.

Omit `python/STANDALONE_SCRIPTS.md` when there are no Python helpers. It replaces
`PYTHON_RULES.md` for standalone helpers. Standalone scripts keep their inline uv metadata,
runtime bounds, invocation and sibling imports. Packaged CLI, web service and Windows
PATH-helper rules require a matching project. An independently packaged subproject keeps
its own rules. A skill calling an external connector does not select MCP server or UI rules.
Graphify keeps its separate opt-in and includes first-party helper code in skill directories.

See `python_setup_files/STANDALONE_SCRIPTS.md` for setup and migration from common-only
or common-plus-Python rules. Keep the guide out of `--rules`.

## PHP Library — `project_type/PHP_LIBRARY.md`

Framework-free Composer packages (`"type": "library"`), typically using Guzzle with PHPUnit unit
tests and live-API integration tests. Pair with `PHP_RULES.md` alone; skip `php/APP.md` and
`DESIGN_RULES.md`. A package that ships web features uses the next type instead.

## PHP Web Framework Library — `project_type/PHP_WEB_FRAMEWORK.md`

Composer packages that other projects install to build a web application, such as a dashboard
framework. Covers shipped routes, templates and assets, child configuration and overrides, session
login ownership, extension points, caller-owned logging and package tests.

| Evidence in the project | Selection |
| --- | --- |
| `"type": "library"` without web features, for example an HTTP client | `PHP_RULES.md` + `project_type/PHP_LIBRARY.md` |
| `"type": "library"` that ships a front controller, routes, templates or assets for child projects | `PHP_RULES.md` + `project_type/PHP_WEB_FRAMEWORK.md`, plus `DESIGN_RULES.md` when it has a UI (a headless package skips it) |
| A deployed PHP application that renders pages, with or without such a framework | `PHP_RULES.md` + `php/APP.md` + `project_type/SERVER_RENDERED_FRONTEND.md` + `DESIGN_RULES.md` |
| SCSS compiled by scssphp / by Dart Sass | `scss/SCSSPHP.md` / `SCSS_RULES.md` |
| Scripts loaded directly / bundled with webpack | `javascript/BROWSER_SCRIPTS.md` / `javascript/BROWSER_WIDGET.md` |

For a dashboard framework with Twig pages, scssphp styles and plain browser scripts, select exactly:

`COMMON_RULES.md`, `IMPLEMENTATION_FLOW.md`, `PHP_RULES.md`,
`project_type/PHP_WEB_FRAMEWORK.md`, `DESIGN_RULES.md`, `scss/SCSSPHP.md`, and
`javascript/BROWSER_SCRIPTS.md`.

Do not combine the framework type with `project_type/PHP_LIBRARY.md`, `php/APP.md`,
`project_type/SERVER_RENDERED_FRONTEND.md`, `project_type/REST_API.md` or a REST auth variant. For
these assets, skip `SCSS_RULES.md`, `JAVASCRIPT_RULES.md` and `javascript/BROWSER_WIDGET.md`.

An existing PHP 8.4 constraint stays. graphify and MCP addons keep their separate opt-in. Setup
recipes are in `php_setup_files/WEB_FRAMEWORK.md`, which is a guide and not a rule selection.

## Frontend SPA — `project_type/FRONTEND.md`

Frontend single-page applications, framework-agnostic. Covers Vite build tooling
(`base: './'` by default or per build target, dev server API proxy), Tailwind CSS with
PostCSS, and OS-aware dark mode or a user-facing theme toggle.

Pair with the framework/language rules, e.g. `SVELTE_RULES.md` and `SCSS_RULES.md`.

For PHP-rendered pages use the server-rendered type instead.

## React + Vite Apps in a pnpm Workspace

Pair `project_type/FRONTEND.md` with `TYPESCRIPT_RULES.md` and
`typescript/PNPM_WORKSPACE.md`. Add `typescript/ELECTRON.md` when the workspace
has an Electron desktop app. `DESIGN_RULES.md` applies. Do not apply
`JAVASCRIPT_RULES.md` to this setup.

## Thunderbird Add-ons

Thunderbird MailExtensions use `javascript/THUNDERBIRD_EXTENSION.md` with
`COMMON_RULES.md`. Add `DESIGN_RULES.md` when the add-on has popup or options UI. Never apply
`JAVASCRIPT_RULES.md` to a Thunderbird add-on.

## Obsidian Plugins

Obsidian community plugins use `typescript/OBSIDIAN_PLUGIN.md` with
`COMMON_RULES.md` and `TYPESCRIPT_RULES.md`. Add `DESIGN_RULES.md` when the plugin has settings
or views. Never apply `JAVASCRIPT_RULES.md` to an Obsidian plugin.

## Server-Rendered PHP Frontend — `project_type/SERVER_RENDERED_FRONTEND.md`

PHP web applications that route requests and render HTML on the server, commonly with Twig. They
may use a local database, consume an API, or both; they are not REST APIs or frontend SPAs. The type
covers server-side routing, page controllers, template rendering, application configuration,
static and media assets, and deployment boundaries. For REST endpoints, use
`project_type/REST_API.md`; for a browser-rendered SPA, use `project_type/FRONTEND.md`.

Pair with `PHP_RULES.md` and `php/APP.md`. Add `DESIGN_RULES.md` because the project has a UI, and
add the rules for asset languages and tools it uses, such as `SCSS_RULES.md` (`scss/SCSSPHP.md`
when scssphp compiles the styles), `javascript/BROWSER_SCRIPTS.md` or `TYPESCRIPT_RULES.md`. Do not
pair this type with the REST API or frontend SPA rules for the same server-rendered application.
The reusable framework package such an application installs uses
`project_type/PHP_WEB_FRAMEWORK.md`.

## Landing Page Content — `project_type/LANDING_PAGE_CONTENT.md`

Content-only repositories mounted as the `sites/` submodule of a multi-site PHP landing-page
framework. Pair with `COMMON_RULES.md` and `DESIGN_RULES.md`; add `SCSS_RULES.md` only when a
`{site}/scss/` folder exists. Skip `PHP_RULES.md` and `php/APP.md`; the framework itself uses the
server-rendered type.

## API Contract — `project_type/API_CONTRACT.md`

Repositories containing shared API contract JSON files and a README, with no application code.
Pair with `COMMON_RULES.md` only; skip language rules.

## Windows Command-Line Helpers — `project_type/WINDOWS_CLI_HELPERS.md`

Folders of `.bat` and `.ps1` wrappers on `PATH`, often with standalone Python helpers and
vendored binaries, without a language manifest. Pair with `COMMON_RULES.md`; add
`AUTOHOTKEY_RULES.md` when `.ahk` scripts exist. Skip `PYTHON_RULES.md` unless a subfolder has
its own `pyproject.toml`, and skip `DESIGN_RULES.md`.

## Flutter app vs. library

Flutter libraries/plugins (pub packages whose only app is `example/`) use
`FLUTTER_RULES.md` alone. Flutter apps add `flutter/APP.md`.

## Python Desktop Host Plugin — `project_type/PYTHON_DESKTOP_PLUGIN.md`

Python extensions loaded and run inside a desktop application's plugin runtime, such as fman
plugins. Pair with `PYTHON_RULES.md`; the rules cover the host API boundary, commands and prompts,
long-running tasks, host-aware file access, settings, dependencies, and tests that can run without
the host installed. Do not apply it to a standalone Python desktop app: use `python/GUI.md` for
PySide6 applications or `python/TKINTER.md` for tkinter applications instead.
