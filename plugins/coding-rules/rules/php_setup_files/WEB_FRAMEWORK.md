# Version
1

Increase this version number whenever this rule file changes.

# PHP Web Framework Library Setup

Setup guide for packages that use `project_type/PHP_WEB_FRAMEWORK.md`. It is guidance to read, not
a rule: never pass it to `apply.py --rules`. Nothing here is installed automatically. The class,
key and package names below are examples; keep the names the package already has.

---

## Which Templates Apply

| Template | Use it for a framework package? |
|---|---|
| The two runners below | Yes, when the package has no runner that does the same |
| `fatal_error_log/` | Optional, in the deployed child. Not part of the package setup |
| `tools/compat-check*.bat`, `tools/rector.*`, `tools/tests-php.bat`, `tools/php_upgrade_config.example.bat` | Only during an approved PHP upgrade |
| `FAST_TESTS.md`, `tools/tests.bat`, `tools/run_tests.bat`, `tools/run_integration_tests.bat`, `tools/get_live_db.bat` | No. They serve an application that tests against a mirror of its live database. A child that works that way may use them |

`tools/run_tests.bat` in this folder calls `tests.bat`, so do not copy it alone as a library runner.

---

## PHP Version and Composer

Keep the constraint the package supports. A package on PHP 8.4 states it like this, and is tested
on PHP 8.4, not only on a newer version:

```json
{
    "type": "library",
    "require": {
        "php": ">=8.4"
    },
    "autoload": {"psr-4": {"Vendor\\Dashboard\\": "src/"}},
    "autoload-dev": {"psr-4": {"Vendor\\Dashboard\\Tests\\": "tests/"}}
}
```

A child installs it with `composer require vendor/dashboard`. When the package is not on
Packagist, the child adds its repository first:

```json
{
    "repositories": [{"type": "vcs", "url": "<repository url>"}]
}
```

---

## Child Bootstrap

The child owns its document root and hands its directories and config to the framework:

```php
<?php
// public/index.php in the child

declare(strict_types=1);

require __DIR__ . '/../vendor/autoload.php';

$root = dirname(__DIR__);
$settings = DashboardSettings::fromArray(require $root . '/config/app.php');

(new Dashboard(
    settings: $settings,
    directories: new ChildDirectories(
        templates: $root . '/templates',
        entities: $root . '/src/Entity',
        languages: $root . '/lang',
        styles: $root . '/resources/scss',
        cache: $root . '/var/cache',
    ),
    logger: $logger, // any PSR-3 logger; leave it out for silence
))->run();
```

`config/app.php` is gitignored. Commit `config/app.php.example` with every required key and
placeholder values.

---

## Public Assets

- The web server's document root is the child's `public/`, never `vendor/`.
- Document how shipped scripts, fonts and images get there: served through a framework route that
  allows only known asset folders, or copied by a documented command.
- With request-time scssphp, the child's cache directory must be writable by the web server.
  Styles follow `scss/SCSSPHP.md`, scripts `javascript/BROWSER_SCRIPTS.md`.

---

## Extension Points to Document

List for children, in the README or `docs/`: override directories and lookup order, template blocks,
route names, config keys, services and hooks, SCSS variables and public script names.

---

## Test Runners

Requires `phpunit/phpunit` in `require-dev` and a `phpunit.xml` with the suites `unit` and
`integration`. Integration tests boot a fixture child from the test tree; they need no live login
and no copy of a live database.

`tools/run_tests.bat`:

```bat
@echo off
setlocal
cd /d "%~dp0.."
echo Running unit tests...
call vendor\bin\phpunit --testsuite unit --debug
set TESTRESULT=%ERRORLEVEL%
exit /b %TESTRESULT%
```

`tools/run_integration_tests.bat`:

```bat
@echo off
setlocal
cd /d "%~dp0.."
echo Running integration tests...
call vendor\bin\phpunit --testsuite integration --debug
set TESTRESULT=%ERRORLEVEL%
exit /b %TESTRESULT%
```

`--debug` prints each test as it runs. The scripts return PHPUnit's own exit code.
