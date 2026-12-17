# Version
1

Increase this version number whenever this rule file changes.

# Python MCP SDK FastMCP Stdio Rules

This is an optional addon. Use it only with explicit user consent, together with `PYTHON_RULES.md`. When the project is also a command-line application, pair it with `project_type/PYTHON_CLI.md`. These requirements target FastMCP from the Python MCP SDK and its stdio transport. Keep the project's supported installed SDK version; do not switch to the separately distributed FastMCP package, introduce a framework migration, or claim compatibility with unrelated SDKs or transports.

## Shared operation boundary

- Keep MCP handlers thin: validate transport input, call the same typed application operations used by the CLI and any local HTTP adapter, then map intentional results and expected failures to the SDK's supported response shape.
- Keep domain validation in the shared operation boundary. SDK schema validation checks input shape but does not replace authorization or business-rule validation.
- Keep MCP SDK types and protocol concerns in the adapter. Shared operations must not print, exit, parse CLI arguments, or depend on MCP or HTTP request/response types.
- Derive tool schemas through the installed SDK's supported typed registration; do not maintain a second handwritten schema that can drift from handler inputs.
- Translate expected domain failures according to the installed SDK's documented behavior. Log unexpected exceptions safely through the centrally configured `AppLogger`, preserve useful context, and never turn failure into a success-shaped empty result.

## Tool exposure and authorization

- Treat explicit tool registration as the allowlist. Register only operations intentionally offered to the MCP client; do not expose every function in a module or infer tools from names.
- For every tool, document its stable name, purpose, typed input and output shape, side effects, and expected errors. Keep descriptions concise and accurate so a caller can choose safely.
- Require explicit human approval before exposing operations that delete or overwrite data, spend money, send messages, change credentials, or alter settings. Tool annotations describe actual behavior but do not enforce authorization; enforce access controls in the operation or deployment boundary where required.
- Validate identifiers, ranges, paths, and other domain inputs in the shared operation layer. Limit access to the intended project data and reject requests outside that scope.

## Stdio protocol boundary

- Reserve stdout exclusively for MCP SDK protocol traffic whenever stdio mode is active. Let the SDK own framing, negotiation, and message serialization.
- Route configured application logs and diagnostics to stderr through `AppLogger`. Disable prompts, banners, progress displays, and other human-oriented output in stdio mode.
- Capture or redirect stdout from child processes and libraries so it cannot corrupt protocol messages. Keep subprocess output bounded and send diagnostics to stderr or a controlled logger.
- Preserve stdout separation on startup errors, tool failures, cancellation, and shutdown. Never print a traceback, warning, or fallback response directly to protocol stdout.
- Launch from a documented, known project directory and load needed settings through the project's normal configuration path. Document the tool scope and shutdown behavior. Do not put credentials in examples.

## Lifecycle and failure cleanup

- Give the SDK lifespan and the application one clear owner for startup resources. Close listeners, clients, child processes, and worker threads when the session ends or startup partially fails.
- Handle cancellation, EOF, interruption, and protocol errors by stopping work and releasing resources. Use bounded waits for workers and child processes; report cleanup failures safely without writing to stdout.
- Ensure logs remain on stderr throughout normal operation and failure cleanup. A cleanup error must not cause the server to emit non-protocol output on stdout.

## Isolated protocol tests

- Test initialization, the exact registered tool list and schemas, successful calls, unknown tools, malformed inputs, domain failures, and output shape without contacting live services.
- Use the Python MCP SDK's supported in-memory client/server testing facilities for protocol behavior. Test the actual installed SDK line; do not install or upgrade an SDK just to make the tests pass.
- Include a bounded subprocess test that launches the real stdio entry point, exercises initialization and a tool call, and proves every stdout message is valid protocol data even when diagnostics are emitted. Capture stderr separately and assert diagnostics do not appear in stdout.
- Bound subprocess and protocol waits. Always close pipes, terminate or stop the process, and join owned threads in cleanup, including assertion and timeout paths.

<!-- steps: review, code -->
## Test implementation recipe

Keep unit tests for shared operations separate from protocol adapter tests. For in-memory protocol tests, create the server and client using the installed SDK's supported context managers and verify the resulting tool schemas and result content rather than matching incidental SDK internals. For the subprocess test, use a small deterministic fixture operation that emits a diagnostic through the configured logger, parse each stdout line as the protocol's JSON message, and assert the expected initialization and call responses. Apply a short per-test timeout and a larger bounded process timeout; cleanup must close stdin to exercise EOF shutdown, wait briefly, then terminate and reap the child if it does not exit.
