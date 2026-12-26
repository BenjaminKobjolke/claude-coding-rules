---
description: Audit the actual codebase for coding-rule violations and report them without auto-fixing. Use when checking whether a project follows the installed coding rules.
---

# Enforce Coding Rules

First run `/coding-rules:apply` to ensure `CODING_RULES.md` and `IMPLEMENTATION_FLOW.md` have the latest rules (this also migrates legacy inlined rules out of CLAUDE.md, and splits the flow out of a pre-split `CODING_RULES.md`).

Then audit the actual project code against those rules. Do NOT auto-fix — report findings and let the user decide what to fix.

## Setup

1. Read `CODING_RULES.md` and `IMPLEMENTATION_FLOW.md` to determine which rules apply to this project. Audit against both. Fallback: if neither exists, read legacy inlined rule blocks (`# Version` + rule title) from `CLAUDE.md`
2. Detect the project language(s) from file extensions and project files
3. Identify source directories — exclude: vendor, node_modules, build output, generated files, .git

## Audit: File & Project-Level Checks

Run these quick structural checks first:

- **README.md exists** — check root directory
- **Test runner scripts exist and show progress** — where the installed rules require the
  common batch runners, check for `tools/run_tests.bat` and `tools/run_integration_tests.bat`.
  Inspect both and any runners they delegate to for output
  delayed until completion, suppressed progress, or long stages without updates. Report static
  evidence with file and line references. If the 60-second update interval cannot be determined
  statically, record that limitation rather than claiming it passes; do not run tests just to time
  them.
- **Docs and skills scope** — when `project_type/DOCS_AND_SKILLS.md` is installed, check
  prose links, paths and examples. For substantive standalone helpers, check focused unit
  and isolated integration coverage and the documented invocation for those tests. Accept
  the isolated command as the runner. Standalone helpers are exempt from application package
  and launch/install/update script requirements. Apply runner and scaffolding checks to
  separately packaged subprojects where their own rules require them.
- **Maximum file length** — find source files exceeding 300 lines (exclude: generated files, config files, test files with many similar cases)
- **No committed secrets** — look for `.env` files with real values, hardcoded API keys, passwords, or tokens in source files

## Audit: Code-Level Checks

Scan source files for these violations. For each, record the file path and line number.

### Use Objects for Related Values
Look for functions/methods with more than 4 parameters. These should use a DTO/config object instead.

### String Constants
Search for the same raw string literal appearing in 3+ different files. These should be centralized in a constants module.

### Error Handling & Logging
- Look for raw output statements (`print`, `console.log`, `echo`, `Console.WriteLine`) used outside of test files — should use structured logging
- Look for scattered try/catch blocks that don't delegate to a centralized error handler
- Where `python/STANDALONE_SCRIPTS.md` applies, check that stdout or the documented file
  carries results, stderr carries diagnostics and failures exit nonzero. The script's
  entry-point error handling and stderr diagnostics satisfy the scoped exception to the
  application logger and handler requirements.

### No God Classes
Flag classes that show warning signs:
- More than 5 public methods
- More than 4 constructor dependencies
- Methods spanning unrelated domains (e.g., validation + database + notification in one class)

### Self-Describing Classes
Look for patterns where field/property lists are hardcoded externally instead of being declared by the class itself through an interface or contract. Common signs:
- Switch statements or if-chains that enumerate fields of another class
- Arrays/lists of field names referencing another class's properties
- Mapping functions that manually list which fields to include

### DRY Violations
Look for obvious code duplication — the same logic block (5+ lines) appearing in multiple files. Flag with both locations.

### Naming Conventions
Check that files, classes, functions, and variables follow the project's language conventions:
- Python/PHP: `snake_case` functions, `PascalCase` classes
- Dart/JS/C#: `camelCase` functions, `PascalCase` classes
- Constants: `UPPER_SNAKE_CASE`

## Audit: Language-Specific Rules

If language-specific rules are in `CODING_RULES.md`, also check those. Common checks:
- **Localization**: hardcoded user-facing strings instead of using the localization library
- **Framework patterns**: not following the framework's recommended patterns (e.g., raw fetch instead of API client, missing Pydantic validation at API boundaries)
- **SCSS specifics**: `@import` instead of `@use`/`@forward` in `.scss` files (allowed when `scss/SCSSPHP.md` is installed); selector nesting deeper than 3 levels; hardcoded color/spacing values that should use variables from `_variables.scss`
- **Flutter Android version-range pins**: only for a project with `android/` and a Gradle
  wrapper. From `android/`, run `gradlew :app:dependencies --configuration
  releaseRuntimeClasspath --console=plain --offline` (read-only, served from the Gradle cache).
  Each module on a `{require [...]}` line that no `resolutionStrategy.force(...)` in
  `android/build.gradle(.kts)` lists is a violation; so is a force block without a comment
  saying why it exists and how to re-derive it. The command exits 0 even when resolution
  fails: if it cannot run or prints `FAILED` lines, record that limitation rather than
  claiming the rule passes.

## Reporting

Present results grouped by rule:

```
## Violations Found

### [Rule Name] — X violations

- `path/to/file.ext:42` — description of the specific violation
- `path/to/file.ext:87` — description of the specific violation

### [Rule Name] — X violations
...

### Rules Passing
- Rule A ✓
- Rule B ✓
```

After presenting the report, ask the user:
1. Which violations they want to fix now
2. Whether any should be marked as acceptable exceptions (with justification)
