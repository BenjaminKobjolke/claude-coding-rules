# Version
1

Increase this version number whenever this rule file changes.

# PHP Web Framework Library Rules (Composer Packages)

These rules apply to a Composer package that other projects install to build a web application,
such as a dashboard framework. The package ships web features: bootstrapping, routes, templates,
translations, styles or browser scripts. The project that installs it is the **child**.

Composer `"type": "library"` alone does not select this file. A framework-free package, such as
an HTTP client, uses `project_type/PHP_LIBRARY.md`. A standalone application, including one built
on such a framework, uses `project_type/SERVER_RENDERED_FRONTEND.md`.

Pair with `COMMON_RULES.md`, `PHP_RULES.md` and, when the package ships a user interface,
`DESIGN_RULES.md`. A headless framework library skips `DESIGN_RULES.md`. Add only the asset rules
the package uses: `scss/SCSSPHP.md` for SCSS compiled by scssphp and
`javascript/BROWSER_SCRIPTS.md` for scripts browsers load without a bundler.

Do not combine this file with `project_type/PHP_LIBRARY.md`, `php/APP.md`,
`project_type/SERVER_RENDERED_FRONTEND.md`, `project_type/REST_API.md` or a REST auth variant.
Setup recipes and test runners are in `php_setup_files/WEB_FRAMEWORK.md`.

---

## What the Package May Ship

- `src/`, a front controller such as `public/index.php`, default routes and config, Twig
  templates, translations, SCSS and browser scripts are part of the product. Adopting these
  rules never requires deleting or moving them.
- Framework and compiler dependencies (Twig, Symfony components, Cycle ORM, scssphp) belong in
  `require` when shipped code uses them. Keep test and analysis tools in `require-dev`, and drop
  a runtime dependency that shipped code no longer uses.
- Keep the PHP constraint the package already supports. See `PHP_RULES.md` → "PHP Version".
- Ship config only as defaults or `.example` files, without secrets or machine paths.

---

## Framework and Child Ownership

The framework owns reusable defaults and the documented bootstrap; the child owns
deployment config, secrets, writable directories, the public document root and log sinks.

- Read config files and environment values only at the documented bootstrap boundary. Pass typed
  settings into services from there; a service never reads a file, an environment variable or a
  global on its own.
- Take every writable path (cache, logs, compiled assets) from the child. Never write into the
  installed package directory under `vendor/`.
- Resolve templates, entities, translations and assets child-before-framework: use the child's
  file when it exists, otherwise the shipped default. A child overrides one file without copying
  the rest.
- Document for each kind of override the directory, the lookup order and what happens when the
  child supplies nothing. A missing optional child directory is not an error.
- Never require a child to edit files in `vendor/`. Add a documented extension point instead.

---

## Authentication and Sessions

- Keep the login owner the package already has, such as session login through XIDA. A library
  type never requires changing the login owner, storing passwords locally or installing REST API
  authentication.
- Check authentication and authorization on the server for every protected page and mutation.
  Hiding a link is not access control.
- Protect state-changing requests with CSRF tokens. Regenerate the session id after login, and
  use `HttpOnly`, `Secure` (on HTTPS) and `SameSite` session cookies.
- Keep credentials and tokens in server-side storage. They never reach templates, browser
  scripts, URLs, exception messages or logs.
- Give the child a documented way to add its own permission checks. A child route must not become
  public because it forgot to opt in to protection.

---

## Extension Points Are Public Contract

These are the compatibility contract with every child:

- public services, interfaces, and classes or hooks documented for extension;
- template names and Twig block names;
- route names, config keys and translation keys;
- asset entry points, SCSS variables and public JavaScript names.

Rules for changing them:

- Removing, renaming or changing the meaning of one breaks children and needs a major version, with
  the migration step in `CHANGELOG.md`. Prefer to deprecate first and keep the old name working.
- Adding an optional one is a minor version.
- Classes documented for extension stay open. Declare other implementation classes `final` or
  mark them `@internal`, but never close a class children already extend without a major version.
- Prefer injected interfaces and hooks for new extension points over new base classes.

---

## Logging and Errors in the Framework

This section overrides the project `Logger` class, central process handler and app error reporting
in `COMMON_RULES.md` and `PHP_RULES.md` for reusable services.

- Services accept a PSR-3 `LoggerInterface` and default to `NullLogger`. They never configure
  Monolog, choose a sink or register a process-wide error handler.
- The documented bootstrap, or the child, chooses the sink and turns uncaught errors into HTTP
  responses. A shipped default handler must be replaceable, and shows a generic message unless
  the child enables debug output.
- Document with `@throws` the errors a child is expected to handle. Let the exceptions the
  underlying framework uses for responses and control flow (not found, access denied, redirect)
  pass through unwrapped.

---

## Tests

- Unit tests cover services without network, database or session.
- Integration tests boot the framework with a small fixture child inside the test tree and cover:
  bootstrapping with and without child directories, route registration and rendering, template,
  translation and asset overrides with their fallback, and authentication boundaries (anonymous
  request, missing permission, invalid CSRF token).
- Replace the login provider and other remote services with test doubles. A live XIDA account or a
  production database mirror is not needed to test the package.
- A change to an extension point gets a test that uses it the way a child does.
- `php_setup_files/WEB_FRAMEWORK.md` has the runners for `tools/`.

---

## README

Document installation with `composer require` (and the `repositories` entry when the package is not
on Packagist), the smallest working child bootstrap, the config keys a child must set, each
override directory, the extension points and how to run both test suites.
