# Version
1

Increase this version number whenever this rule file changes.

# PHP REST API — Session Authentication

Applies on top of `project_type/REST_API.md` when the API's primary authentication is a PHP session created by a login endpoint, with separate user and machine roles, and a static API key guards only health and version checks.

## Session Model

A login creates a server-side PHP session. Only that session authenticates protected routes. The two roles are:

- `user`: a database account with a `user_id`.
- `machine`: a headless integration authenticated by a config credential, with no `user_id`.

Store only `role`, `user_id` (users only), `logged_in_at`, and `last_seen_at` in the session. Define their keys in `Constants`; do not store passwords, API keys, or other authentication data there. The health key authenticates no route beyond health and version checks.

## Session Lifecycle
<!-- steps: review, code -->

Use one `SessionStarter` to configure the session before `session_start()`:

```php
ini_set('session.use_strict_mode', '1');
ini_set('session.use_only_cookies', '1');
ini_set('session.use_trans_sid', '0');
session_set_cookie_params([
    'lifetime' => 0,
    'path' => $apiBasePath,
    'secure' => $isHttps, // false only for local HTTP
    'httponly' => true,
    'samesite' => 'Lax',
]);
session_start();
```

Health and version routes never start a session. Choose one session ID transport for the project and document it in `docs/AUTH.md`:

- **Cookie:** use an HttpOnly, Secure cookie outside local HTTP, SameSite=Lax, scoped to the API base path. Never put the session ID in a response body.
- **Header:** for non-browser clients, read a non-empty `X-Session-Id` using the `RequestHeader::get()` convention from `API_KEY_AUTH.md`. Accept only IDs matching PHP's session ID character set, pass the ID to `session_id()` before starting the session, and return `sessionId` from login.

Never read a session ID from a query parameter or request body.

`POST /api/v1/auth/login` validates credentials and calls `session_regenerate_id(true)` before writing role data. Return `{loggedIn, role}` and include `sessionId` only for header transport. Unknown users and wrong passwords receive the same `401` message. `GET /api/v1/auth/session` returns `{loggedIn, role, username}`.

Configure `session_idle_minutes` and `session_max_hours`. Track activity in `last_seen_at`; when either limit expires, destroy the session and return `401`. `POST /api/v1/auth/logout` clears `$_SESSION`, expires the cookie, calls `session_destroy()`, and succeeds when repeated.

Check both limits in the authentication middleware before allowing the request through:

```php
$now = time();
$idleSeconds = $now - $session['last_seen_at'];
$ageSeconds = $now - $session['logged_in_at'];
if ($idleSeconds > $idleLimit || $ageSeconds > $absoluteLimit) {
    destroySession();
    return $this->unauthorized($response);
}
$session['last_seen_at'] = $now;
```

Use the configured limits as the source of truth; PHP's garbage-collection lifetime is cleanup, not an authorization check. Update `last_seen_at` only after a valid session passes the expiry check. Never extend the absolute limit when a request arrives.

Reload the user by ID on each request and reject deactivated users. After middleware reads an unchanged session, call `session_write_close()` once so parallel requests do not queue on PHP's session lock.

Do not store a password or credential in session state. On logout and expiry, clear the session data and expire the cookie using the same path and cookie attributes used at session start. Send authentication failures with the standard JSON error body from `REST_API.md`; do not return `200` with an error flag.

## Machine Credentials
<!-- steps: review, code -->

Keep `machine_username` and `machine_password` in `config/app.php`, with placeholders in `config/app.php.example`. An empty value disables machine login. Compare both values with `hash_equals`. Verify user passwords with `password_verify`; when an existing database uses a legacy hash scheme, contain it in one `PasswordVerifier` class.

## Endpoint Authorization
<!-- steps: review, code -->

Attach `SessionAuthMiddleware` to protected route groups. It returns `401` without a valid session and sets `auth_type` to `session`, `role`, and `user_id` for users. Apply `RequireRoleMiddleware` to each group with `user` or `machine`; classify every route as user-only, machine-only, or shared in its group. Do not put action allowlists in routers or controllers. A valid session with the wrong role receives `403`.

User-only controllers get the identity through `$this->getUserId($request)`. A shared route that acts on a user uses the session identity for users and a validated parameter for machines.

```php
$app->group('/api/v1/health', function (RouteCollectorProxy $group): void {
    $group->get('', HealthController::class . ':health');
})->add(HealthKeyMiddleware::class);

$app->group('/api/v1/machine', function (RouteCollectorProxy $group): void {
    // Machine-only integration routes
})->add(RequireRoleMiddleware::machine())->add(SessionAuthMiddleware::class);

$app->group('/api/v1/users', function (RouteCollectorProxy $group): void {
    // User-only routes
})->add(RequireRoleMiddleware::user())->add(SessionAuthMiddleware::class);

$app->group('/api/v1/shared', function (RouteCollectorProxy $group): void {
    // Routes available to both roles
})->add(SessionAuthMiddleware::class);
```

## Health and Version Key
<!-- steps: review, code -->

Place `GET /api/v1/health` and `GET /api/v1/version` in their own group with `HealthKeyMiddleware`. It reads `X-Api-Key` (`Constants::HEADER_API_KEY`) and uses `hash_equals` against `config['health_api_key']`. An empty configured value rejects every request. These routes start no session, access no user data, and perform no writes. `SessionAuthMiddleware` ignores `X-Api-Key`; the key never opens another route.

## CORS and CSRF
<!-- steps: review, code -->

Extend the shared `CorsMiddleware` from `REST_API.md`. For cookie transport, configure an explicit allowed origin instead of `*` and send `Access-Control-Allow-Credentials: true`. Require state-changing requests to use `Content-Type: application/json` to block plain form posts.

For header transport, add `X-Session-Id` and `X-Api-Key` to `Access-Control-Allow-Headers`; do not send the credentials flag.

## Session Authentication Tests
<!-- steps: review, code -->

`ApiTestCase::createAuthenticatedRequest()` takes a role, logs in a seeded user or machine account, and attaches the session using the selected transport. Set `session.save_path` to a temporary directory in tests. Add focused tests for:

- User login sets role `user` and `user_id`.
- Machine login sets role `machine` without `user_id`.
- Wrong password and missing session return `401`.
- Login changes the session ID; a session ID in the query string is ignored.
- Idle expiry and absolute expiry each return `401`.
- Logout invalidates the session and is safe when repeated.
- A deactivated user receives `401`.
- A user on a machine-only route receives `403`.
- A machine on a user-only route receives `403`.
- The health key works on health and version only; on a protected route it gets `401`.
- An empty `health_api_key` rejects requests.
- Health and version routes start no session.

## Manual Session Testing and Documentation
<!-- steps: review, code -->

Test cookie transport with curl's `-c cookies.txt -b cookies.txt` options, or header transport with `-H "X-Session-Id: $SESSION_ID"`. Call health routes with `-H "X-Api-Key: $HEALTH_API_KEY"`.

Record the selected transport, roles, a route-to-role table, session limits, and health key scope in `docs/AUTH.md`. The endpoint README authentication note names the session and the role each group requires. In Hoppscotch, header transport stores the login session ID in `<<session_id>>`; health requests use `<<health_api_key>>`.
