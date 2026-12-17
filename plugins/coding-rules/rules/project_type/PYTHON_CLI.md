# Version
1

Increase this version number whenever this rule file changes.

# Python CLI and Watcher Rules

Pair this project type with `COMMON_RULES.md` and `PYTHON_RULES.md`. Use it for a packaged Python command-line application, watcher, or utility with installed entry points or commands such as `argparse`. Keep the selected parser and command interface unless the project has a separate approved migration. A package that only happens to depend on an MCP SDK is not necessarily an MCP server; select the optional Python MCP addon only when the project actually exposes tools over the supported transport.

## Entry points and command behavior

- Keep imports safe: importing a package or its modules must not parse arguments, start threads, open sockets, perform network or file mutations, or exit the process. Put executable setup behind a small `main()` function and the `if __name__ == "__main__":` guard where appropriate.
- Keep console entry points thin. Parse explicit arguments and configuration at the command boundary, call typed application operations, present their results, and translate expected failures into documented nonzero exit codes. Do not hide operational failure behind a success-shaped default.
- Support noninteractive operation for watcher and automation use. Do not require a prompt, terminal, or a particular working directory unless that requirement is explicit and documented. If a command needs a project directory, resolve and validate it deliberately.
- Keep argument parsing, user-facing presentation, protocol-specific types, and process exits at their respective boundaries. The shared operation layer must not parse CLI arguments, print output, or terminate the process.
- Distinguish intentional command-result output from logging. Results that form the CLI contract may go to stdout; diagnostics and operational logs must use the centrally configured `AppLogger` from `app_logger.py` and its configured sink.

## Shared operations and state

- Put business operations in one typed application layer. The CLI, any MCP server, and any local HTTP adapter call that same layer instead of implementing parallel behavior.
- Validate domain rules in that shared boundary; transport schema validation alone is not sufficient. Return intentional typed values and use explicit error types for expected failures.
- Keep transport and presentation concerns outside shared operations: no CLI parser objects, MCP SDK types, HTTP request or response objects, direct output, or process control in the operation layer.
- When watcher, HTTP, and MCP callers can access shared mutable state concurrently, make synchronization and ownership explicit. Protect the whole invariant with a lock, queue, or single owner rather than relying on incidental execution order.

## Resource lifecycle

- Make startup and shutdown ownership explicit for listeners, worker threads, child processes, file handles, and other long-lived resources. Prefer a context manager or a single application lifecycle owner.
- If startup partially succeeds and a later step fails, close every resource already acquired before propagating the failure. Cleanup must also run when initialization, a command, or a protocol session fails.
- Handle normal interruption and shutdown signals without leaving workers or sockets running. Use bounded waits, report a wait that exceeds its limit, and avoid unbounded joins or shutdown calls.
- Test lifecycle behavior in isolation, including partial-startup failure, normal shutdown, interruption, and shared-state synchronization where applicable. Tests must guarantee cleanup even when an assertion fails.

## Optional local HTTP diagnostics

These requirements apply only when the project actually provides a local diagnostic endpoint; this rule does not require adding one.

- Retain the standard-library `http.server` support for local diagnostics when it fits the project. Bind explicitly to the loopback interface and use the configured port; do not expose the listener on a public or LAN interface by default.
- Define a narrow route and method allowlist. Reject unknown routes and unsupported methods. Bound request size and processing time, validate every supplied value, and return safe diagnostic data without secrets, arbitrary local files, or internal exception details.
- Route HTTP access and error logs through the centrally configured `AppLogger`; do not let the handler write ad-hoc diagnostics to stdout.
- Stop the listener from a different thread while `serve_forever` is running, close its socket, and join its serving thread with a bounded wait. Cover cleanup when startup or request handling fails.
- Test loopback behavior conditionally on an ephemeral port, with explicit assertions for the intended routes and cleanup in a `finally` block or equivalent fixture.
- Remote or public HTTP exposure needs its own service design, access controls, and deployment review. A loopback diagnostics listener does not make this project an ASGI web service and does not select `project_type/PYTHON_WEB_SERVICE.md`.

## CLI and lifecycle tests

- Test argument parsing and command results without starting unrelated application resources. Cover documented arguments, invalid input, exit-code mapping, and that importing entry-point modules has no side effects.
- Test shared operations independently from CLI formatting and protocol adapters, including domain validation and expected failures.
- Keep integration tests isolated from live services and user data. Use temporary directories, ephemeral loopback ports, bounded subprocess timeouts, and guaranteed process, pipe, socket, and thread cleanup.
