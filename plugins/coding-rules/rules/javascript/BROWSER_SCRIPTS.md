# Version
1

Increase this version number whenever this rule file changes.

# Browser Script Rules (No Bundler)

These rules apply to hand-written `.js` files that browsers load directly, for example scripts
shipped by a PHP web framework or a server-rendered application. Use this file instead of
`JAVASCRIPT_RULES.md`, which covers Bun and Node command-line programs. WordPress scripts use
`wordpress/BROWSER_JAVASCRIPT.md`; webpack widgets use `javascript/BROWSER_WIDGET.md`. See
`COMMON_RULES.md` for general rules and `DESIGN_RULES.md` for interface decisions.

---

## Keep the Loading Model

- The committed file is what the browser runs. Write syntax the supported browsers understand.
- Do not add Bun, TypeScript, a `package.json`, a bundler or a new test runner to adopt these
  rules. Each needs its own approved change.
- Keep a classic script classic and a `type="module"` script a module. Converting one changes its
  scope, timing and strictness, and breaks pages that rely on its globals.
- Keep the documented load order and use `defer` instead of relying on a script's place in the
  page. Load a script only on pages that need it.
- Keep third-party files unchanged in their own folder, with version and license noted. Exclude
  them from linting and analysis.

---

## Scope and Public Names

- Wrap a classic script in an IIFE with `'use strict'`. Expose at most one project-prefixed
  global object and add features to it.
- Names on that object, custom event names and `data-` attributes that other projects use are
  public. Renaming or removing one is a breaking change.
- Make initialization idempotent: running it twice on the same element adds no second listener.
  Take a root element as the argument, so content loaded later can be initialized the same way.
- Find elements through `data-` attributes or classes inside that root, and exit quietly when the
  page does not contain them. Do not rely on ids for components that can appear twice.

---

## Data from the Server

- Pass URLs, translated texts, settings and the CSRF token from the template through `data-`
  attributes or one JSON element. Escape them for that context in the template.
- Read this config once through a function that checks types and sets defaults.
- Do not hardcode user-facing texts, routes or hosts in a script. Never pass credentials or
  API tokens to the browser.

---

## Safe Page Updates

- Insert text with `textContent` and build elements through DOM functions. Use `innerHTML` only for
  HTML that the project's own server rendered and escaped.
- Check a URL's scheme before assigning a value from data to `href` or `src`.
- Keep keyboard use, focus and ARIA state correct when a script shows, hides or replaces content.

---

## Requests

- Send the CSRF token with every state-changing request. The server still checks login,
  permission and input.
- Check `response.ok` and the content type before reading the body.
- Every request has a visible failure state: show a translated message, enable the controls
  again and log the error. Send an expired session to the login flow.
- Block double submits while a request runs, and ignore answers that arrive for an older request.

---

## Logging

Use one shared `logger` with `debug`, `info`, `warn` and `error`, with its level set from the server
config. Only the logger calls `console`. Never log tokens or personal data.

---

## Names and Tests

- `camelCase` functions and variables, `PascalCase` classes, `UPPER_SNAKE_CASE` constants. Keep
  selectors and event names in constants at the top of the file. Follow the file naming in use.
- Keep page wiring thin and put logic into small functions. Test them with the runner the project
  already has.
- Without a runner, check each change in a browser: the feature works, a failed request shows its
  error state, and the console shows no errors.
