# Version
1

Increase this version number whenever this rule file changes.

# SCSS Rules (scssphp)

These rules apply when PHP compiles SCSS with `scssphp/scssphp`, at request time or in a PHP
build step. Use this file instead of `SCSS_RULES.md`, which covers Dart Sass projects. See
`COMMON_RULES.md` for general rules and `DESIGN_RULES.md` for tokens, color and layout decisions.
Landing-page content repositories keep the choice in `project_type/LANDING_PAGE_CONTENT.md`.

---

## Keep the Compiler and Its Syntax

- Composer selects the compiler. Write only syntax that the locked scssphp version supports, and
  check its release notes before using a newer Sass feature.
- Existing `@import` stays valid here. Moving to `@use` / `@forward`, upgrading scssphp or
  replacing it needs its own approved change with a comparison of the compiled CSS.
- Do not add Node, npm, Vite, PostCSS or Stylelint to adopt these rules, and do not turn
  request-time compilation into a build step.
- Keep existing entry points and their output URLs. Children and templates refer to them.

---

## Source Files

- One entry file per stylesheet; partials start with `_`. Import shared variables and mixins
  before the components that use them, because `@import` shares one global scope.
- Define colors, spacing, font sizes and breakpoints once as tokens. Declare tokens a child may
  override with `!default`, and load the child's values first.
- Prefix the package's variables, mixins and classes so they cannot collide with a child's.
- Nest at most three levels and keep selector specificity low, so a child can override a rule
  without `!important`.

---

## Finding Files: Child Before Framework

- Resolve entry points and imports child-before-framework: the child's file wins, and the
  shipped file is the fallback.
- Include roots come only from trusted bootstrap config, never from a request.
- When a request names a stylesheet, match it against known entry points, or resolve it with
  `realpath()` and confirm that the result is inside an allowed root. Reject `..`, absolute paths
  and stream wrappers. Return 404 without showing the path.

---

## Cache

- Compile only when something changed. The cache key or freshness check covers the entry file,
  every file it imported (scssphp reports them), the include roots, the injected variables, the
  output style and the compiler version.
- A new child override for a file that came from the framework must also invalidate the cache.
- The child configures the writable cache directory. Never write into `vendor/`.
- Write to a temporary file and rename it, so a parallel request never reads half a stylesheet.

---

## Errors

- On a compile error, log the message, file and line through the injected logger. Serve the last
  good CSS when there is one, otherwise a generic error response.
- Show source paths or SCSS excerpts only when debug output is on.
- Never cache a failed or empty result as a good one.

---

## Tests

Compile the shipped entry points in an integration test. Cover a child override, the fallback to
the shipped file, a changed partial that invalidates the cache, a rejected path outside the
roots, and a compile error.
