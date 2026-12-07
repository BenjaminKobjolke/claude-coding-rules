# Version
15

Increase this version number whenever this rule file changes.

# PHP REST API Rules

These rules apply to PHP REST API projects using Slim 4 + Cycle ORM.
See `COMMON_RULES.md` for rules that apply to all languages.
See `PHP_RULES.md` for general PHP rules and `php/APP.md` for config files, timezone handling, and batch files.

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Framework | Slim 4 (PSR-7 HTTP) |
| ORM | Cycle ORM 2.x with annotations |
| Authentication | One variant from `project_type/rest_api/` |
| Database | MySQL/MariaDB |
| Schema Migration | Cycle `SyncTables` (auto-migration) |

---

## Project Structure

```
project/
├── .htaccess                   # Root rewrite to public/
├── config/
│   ├── app.php                 # Application settings (gitignored)
│   ├── app.php.example         # Template for app.php
│   ├── database.php            # Database connection (gitignored)
│   └── database.php.example    # Template for database.php
├── docs/
│   ├── FATAL_ERROR_LOG.md      # Fatal PHP errors before Slim starts
│   └── endpoints/              # Endpoint documentation (one .md per endpoint + README.md index)
├── hoppscotch/                 # API testing collections (one .json per feature group)
├── lang/                       # Localization JSON files (if needed)
├── public/
│   ├── .htaccess               # rewrite + mod_deflate for JSON
│   ├── fatal-log.php           # Standalone fatal error log viewer
│   └── index.php               # Application entry point
├── src/
│   ├── Bootstrap/
│   │   └── FatalErrorLog.php   # Early fatal error recorder
│   ├── Config/
│   │   └── Routes.php          # Route definitions
│   ├── Container.php           # PSR-11 DI Container
│   ├── Controller/             # Request handlers
│   │   └── AbstractController.php
│   ├── Database/
│   │   └── OrmFactory.php      # ORM bootstrap + SyncTables
│   ├── Entity/                 # Cycle ORM entities
│   ├── Exception/              # Custom exceptions
│   ├── Helper/                 # Utility helpers
│   ├── Middleware/              # HTTP middleware
│   │   ├── AuthMiddleware.php          # from the chosen auth variant
│   │   ├── ConditionalGetMiddleware.php
│   │   └── CorsMiddleware.php
│   ├── Presenter/              # Response formatters
│   ├── Repository/             # Data access layer
│   ├── Service/                # Business logic layer
│   └── Util/                   # General utilities
├── tests/
│   ├── TestCase/
│   │   └── ApiTestCase.php     # Base test class
│   └── Api/                    # API test files
├── tools/
│   ├── run_tests.bat            # Run PHPUnit
│   ├── analyze_code.bat        # Run code analysis
│   ├── fix_issues.bat          # Auto-fix code issues
├── composer.json
├── phpunit.xml
└── README.md
```

---

## Fatal Error Log (BINDING)
<!-- steps: review, code -->

A fatal PHP error before Slim starts can leave the client with an empty `500` and no application
log entry. Every API must register a standalone recorder before Composer's autoloader so it can
record crashes that prevent the rest of the application from booting.

- Keep the recorder in `src/Bootstrap/FatalErrorLog.php`. It uses only the PHP standard library
  and is loaded by `require_once` with its file path; do not load it through Composer.
- Register its shutdown handler in `public/index.php` immediately after
  `declare(strict_types=1);`, before `vendor/autoload.php`.
- Provide a standalone `public/fatal-log.php` viewer that does not use Twig, the Container, or the
  autoloader. The page must remain usable when `vendor/` is broken.
- Accept the viewer password only in a `POST` field, read the expected value from
  `admin_token_password`, and compare non-empty values with `hash_equals`. A missing or empty
  configured password disables the viewer; a wrong password returns `403`.
- Escape the displayed log. Support `POST format=text` as a `text/plain` response for scripts.
  Send `Cache-Control: no-store` and `X-Robots-Tag: noindex` headers.
- Limit the active log to 1 MB by rotating it to one generation (`.1`) before the next write when
  it is oversized. The viewer's clear action empties the active log and removes the rotated file.
- This viewer is the sanctioned exception to the Twig rule: Twig depends on Composer, which may
  be the source of the fatal error. It also has no rate limiter because this early-boot page must
  not depend on the database-backed API limiter; the password remains its access guard.

The example class, viewer, test, documentation and installation instructions are in
`php_setup_files/fatal_error_log/`. Turbo Habits API is the reference implementation.

---

## App Error Report Intake (BINDING)

Applies when this API serves an app covered by `COMMON_RULES.md` → "App Error Reporting (BINDING)". This intake is distinct from the fatal error log, which records crashes in the API's own boot process.

- Accept reports at `POST /api/v1/app-errors` from guests; link a report to an account when a valid user token is provided. Treat an invalid token as a guest submission rather than rejecting the report.
- Validate through an input value object. Redact and cap all report text again on the server. Do not store the client IP address, request headers, or request body.
- Rate-limit by socket address, ignoring `X-Forwarded-For`, with a configurable limit. Apply configured retention and prune expired reports.
- Provide a protected `GET` read route on the same resource for admins or the scheduled check only. Guard it using the API's auth variant: an admin role for JWT auth, an admin key for API-key auth, or the machine role for session auth. Follow "List Endpoints: Paging, Sorting, Filtering (BINDING)" with filters for kind, platform, app version, and time range, ordered newest first.
- Document submission and retrieval in `docs/APP_ERROR_REPORTS.md` and the API testing collection.

Turbo Habits API is the intake reference.

---

## Entry Point
<!-- steps: review, code -->

`public/index.php` bootstraps the Slim application with WAMP-compatible base path detection:

```php
<?php

declare(strict_types=1);

// Register before Composer: a broken vendor/ can fail before the app logger is available.
require_once __DIR__ . '/../src/Bootstrap/FatalErrorLog.php';
\App\Bootstrap\FatalErrorLog::register();

require __DIR__ . '/../vendor/autoload.php';

// PHP notices/deprecations must never corrupt JSON response bodies.
// Real Throwables still reach the Slim error middleware.
error_reporting(E_ALL & ~E_DEPRECATED & ~E_USER_DEPRECATED);
ini_set('display_errors', '0');

use Slim\Factory\AppFactory;
use App\Container;

$container = new Container(__DIR__ . '/..');
AppFactory::setContainer($container);
$app = AppFactory::create();

// Auto-detect base path for subdirectory installations (e.g., WAMP)
$scriptDir = str_replace('\\', '/', dirname($_SERVER['SCRIPT_NAME']));
$basePath = preg_replace('#/public$#', '', $scriptDir);
if ($basePath !== '') {
    $app->setBasePath($basePath);
}

$app->addBodyParsingMiddleware();
$app->addRoutingMiddleware();
// displayErrorDetails from config: `true` prints SQL errors and stack traces to every client.
$app->addErrorMiddleware((bool) ($container->getConfig()['debug'] ?? false), true, true);
$app->add(\App\Middleware\CorsMiddleware::class);

(require __DIR__ . '/../src/Config/Routes.php')($app);

$app->run();
```

---

## Dependency Injection Container
<!-- steps: review, code -->

Implement PSR-11 `ContainerInterface`. Use `match` dispatch for service resolution with lazy-loaded singletons:

```php
class Container implements ContainerInterface
{
    private string $baseDir;
    private ?ORMInterface $orm = null;

    /** @var array<string, mixed> */
    private array $instances = [];

    public function __construct(string $baseDir)
    {
        $this->baseDir = $baseDir;
    }

    public function get(string $id): mixed
    {
        if (isset($this->instances[$id])) {
            return $this->instances[$id];
        }

        return match ($id) {
            OrmFactory::class => $this->getOrmFactory(),
            HabitService::class => $this->getHabitService(),
            // ... more services
            default => throw new \RuntimeException("Service not found: $id"),
        };
    }

    public function has(string $id): bool
    {
        return in_array($id, [
            OrmFactory::class,
            HabitService::class,
            // ... same list
        ], true);
    }
}
```

### Singleton Pattern

Use nullable private properties for services that must be shared (ORM, auth, logger). Use direct `new` for stateless services:

```php
// Singleton — shared instance
public function getOrmFactory(): OrmFactory
{
    if ($this->ormFactory === null) {
        $this->ormFactory = new OrmFactory(
            $this->getDatabaseConfig(),
            $this->baseDir . '/src/Entity'
        );
    }
    return $this->ormFactory;
}

// Non-singleton — fresh instance each call
public function getHabitService(): HabitService
{
    return new HabitService(
        $this->getOrm(),
        $this->getEntityManager(),
        $this->getLogger()
    );
}
```

### Splitting a Growing Container

When the Container exceeds the file line limit, move domain-grouped factory methods into a
trait used by the Container (e.g. `ContainerIntegrationServices` holding the Twig, push
notification, and cron-queue factories):

```php
class Container implements ContainerInterface
{
    use ContainerIntegrationServices;
    // core factories stay here
}
```

This is the sanctioned exception to the no-behavior-traits rule: the trait holds only
stateless factory methods and has exactly one consumer — it exists purely to keep the
Container file navigable.

### APP_ENV for Test Environment

Disable external services (push notifications, third-party APIs) in test environment:

```php
$isTestEnv = ($_ENV['APP_ENV'] ?? null) === 'testing';
$enabled = $isTestEnv ? false : ($config['enabled'] ?? false);
```

---

## Route Organization
<!-- steps: review, code -->

Define routes in `src/Config/Routes.php` as a closure that receives the Slim `App`. Group protected routes with `AuthMiddleware`:

```php
return function (App $app): void {
    // Health check
    $app->get('/', function ($_request, $response) {
        $data = ['name' => 'My API', 'version' => '1.0.0', 'status' => 'ok'];
        $response->getBody()->write(json_encode($data));
        return $response->withHeader('Content-Type', 'application/json');
    });

    // Public routes (no auth)
    $app->post('/api/v1/auth/init', [AuthController::class, 'initOAuth']);
    $app->post('/api/v1/auth/callback', [AuthController::class, 'callback']);

    // Protected routes
    $app->group('/api/v1', function (RouteCollectorProxy $group): void {
        $group->get('/habits', [HabitController::class, 'index']);
        $group->post('/habits', [HabitController::class, 'create']);
        $group->get('/habits/{id:[0-9]+}', [HabitController::class, 'show']);
        $group->patch('/habits/{id:[0-9]+}', [HabitController::class, 'update']);
        $group->delete('/habits/{id:[0-9]+}', [HabitController::class, 'delete']);
    })->add(AuthMiddleware::class);
};
```

### Route Conventions

- Use `/api/v1/` prefix for all API routes
- Use `[0-9]+` regex for numeric route parameters
- Use `[ControllerClass::class, 'method']` syntax for handlers
- Group related routes logically (habits, friends, feed, etc.)

---

## AbstractController
<!-- steps: review, code -->

All controllers extend `AbstractController` which provides response helpers and request utilities:

```php
abstract class AbstractController
{
    protected Container $container;

    public function __construct(Container $container)
    {
        $this->container = $container;
    }

    // Response helpers
    protected function json(array $data, int $status = 200): ResponseInterface;
    protected function error(string $message, int $status = 400, ?array $details = null): ResponseInterface;
    protected function notFound(string $message = 'Resource not found'): ResponseInterface;
    protected function unauthorized(string $message = 'Unauthorized'): ResponseInterface;
    protected function forbidden(string $message = 'Forbidden'): ResponseInterface;
    protected function validationError(array $errors): ResponseInterface;
    protected function created(array $data): ResponseInterface;
    protected function noContent(): ResponseInterface;

    // Request utilities
    protected function getUserId(ServerRequestInterface $request): ?string;
    protected function getBody(ServerRequestInterface $request): array;
    protected function getQueryParam(ServerRequestInterface $request, string $name, mixed $default = null): mixed;
}
```

### Error Response Format

All errors follow a consistent JSON structure:

```json
{
    "error": true,
    "message": "Validation failed",
    "details": ["name is required"]
}
```

### ValidationException

Services throw a `ValidationException` carrying a `field => message` map; controllers map it
to a 422 response via `validationError()` with the map as `details`:

```php
class ValidationException extends \Exception
{
    /** @param array<string, string> $errors */
    public function __construct(private array $errors, string $message = 'Validation failed')
    {
        parent::__construct($message);
    }

    /** @return array<string, string> */
    public function getErrors(): array
    {
        return $this->errors;
    }
}
```

---

## Service Layer
<!-- steps: review, code -->

Services contain business logic. They receive `ORMInterface` and `EntityManagerInterface` via constructor injection and resolve repositories from ORM:

```php
class HabitService
{
    private ORMInterface $orm;
    private EntityManagerInterface $em;
    private HabitRepository $habitRepo;

    public function __construct(
        ORMInterface $orm,
        EntityManagerInterface $em
    ) {
        $this->orm = $orm;
        $this->em = $em;
        /** @var HabitRepository $habitRepo */
        $habitRepo = $orm->getRepository(Habit::class);
        $this->habitRepo = $habitRepo;
    }

    public function createHabit(string $userId, array $data): Habit
    {
        $habit = Habit::create($userId, $data['name']);
        $this->em->persist($habit);
        $this->em->run();
        return $habit;
    }
}
```

---

## Repository Pattern
<!-- steps: review, code -->

Repositories extend `Cycle\ORM\Select\Repository` with typed generics. They encapsulate all database queries:

```php
use Cycle\ORM\Select\Repository;

/**
 * @extends Repository<Habit>
 */
class HabitRepository extends Repository
{
    /**
     * @return Habit[]
     */
    public function findByUserId(string $userId): array
    {
        return $this->select()
            ->where('user_id', $userId)
            ->where('deleted_at', null)
            ->where('archived', false)
            ->orderBy('order', 'ASC')
            ->fetchAll();
    }

    public function findByIdAndUser(int $id, string $userId): ?Habit
    {
        return $this->select()
            ->where('id', $id)
            ->where('user_id', $userId)
            ->where('deleted_at', null)
            ->fetchOne();
    }
}
```

### Repository Conventions

- Default to excluding soft-deleted records (`deleted_at IS NULL`)
- Default to excluding archived records where applicable
- Use `fetchAll()` for collections, `fetchOne()` for single results
- Collection queries behind a list endpoint take a `ListQuery` and never return an unbounded
  `fetchAll()` (see "List Endpoints: Paging, Sorting, Filtering")
- Order by a consistent default (e.g., `order ASC`)

---

## Entity Pattern
<!-- steps: review, code -->

Entities use Cycle ORM annotations. Follow these conventions:

```php
use Cycle\Annotated\Annotation\Entity;
use Cycle\Annotated\Annotation\Column;

#[Entity(repository: HabitRepository::class, table: 'habits')]
class Habit
{
    // Class constants for enum-like values
    public const COMPLETION_TYPE_CHECKBOX = 'checkbox';
    public const COMPLETION_TYPE_NUMERIC = 'numeric';

    #[Column(type: 'primary')]
    public int $id;

    #[Column(type: 'string', name: 'user_id')]
    public string $userId;

    #[Column(type: 'string')]
    public string $name = '[]';

    #[Column(type: 'datetime', nullable: true, name: 'deleted_at')]
    public ?\DateTimeImmutable $deletedAt = null;

    // Static factory method
    public static function create(string $userId, string $name): self
    {
        $entity = new self();
        $entity->userId = $userId;
        $entity->name = NameHelper::encode([$name]);
        return $entity;
    }

    // Serialization
    public function toArray(): array
    {
        return [
            'id' => $this->id,
            'user_id' => $this->userId,
            'name' => $this->getNames(),
        ];
    }

    // Domain methods
    public function getNames(): array
    {
        return NameHelper::decode($this->name);
    }

    public function setNames(array $names): void
    {
        $this->name = NameHelper::encode($names);
    }
}
```

### Entity Conventions

- Use `#[Entity]` annotation with explicit `repository` and `table`
- Use class constants for enum-like string values
- Provide `static create()` factory methods instead of complex constructors
- Provide `toArray()` for API serialization
- Use soft deletes (`deleted_at` column) instead of hard deletes
- Map column names with `name:` when PHP property uses camelCase

---

## Presenter Pattern
<!-- steps: review, code -->

Presenters handle complex response formatting. They are read-only and receive ORM + services to assemble responses:

```php
class SharedHabitPresenter
{
    private ORMInterface $orm;
    private HabitService $habitService;

    public function __construct(ORMInterface $orm, HabitService $habitService)
    {
        $this->orm = $orm;
        $this->habitService = $habitService;
    }

    public function present(Habit $habit, SharedHabit $share, string $viewerUserId): array
    {
        $base = $habit->toArray();
        $base['type'] = 'shared';
        $base['creator'] = false;
        $base['share_mode'] = $share->mode;
        return $base;
    }
}
```

### When to Use Presenters

- Response requires data from multiple entities or services
- Response includes computed fields not stored in the database
- Complex grouping or transformation of data (e.g., `completions_by_user`)
- Keep controllers thin by moving formatting logic to presenters

---

## Screen Overview Endpoints (BINDING)

- Load all initial API data for a visible client page or screen with **one request**. Reuse an
  existing list or detail endpoint when it already provides that data. When a screen otherwise
  needs several calls (such as a list, counts, and related entities) or one detail call per list
  item (N+1), add a purpose-built endpoint named after the screen, such as
  `GET /api/v1/dashboard` or `GET /api/v1/habits/overview`.
- Build the overview response with a Presenter; keep the controller thin.
- Preload relations with Cycle `load()` as documented in `php/APP.md` -> "Eager Loading with
  `load()`", or use one batched repository query for unrelated records. Never query once per
  row, which only moves the N+1 problem to the server.
- Return only what the screen shows, using slim rows as described in "Response Size and Mobile
  Data". Keep detail data on the detail endpoint.
- Follow the existing endpoint documentation and Hoppscotch rules. Add one `ApiTestCase` test
  asserting that the response contains every block required for the initial display.
- A list block inside an overview response is the first page of that list, with the same `total`,
  `limit` and `offset` fields; further pages come from the list endpoint.

---

## List Endpoints: Paging, Sorting, Filtering (BINDING)

The API answers the question; the client displays the answer. A client that has to download a
whole collection to put it in order, narrow it down or count it is a missing API feature
(tickets-api knowledge list, 2026-10: the list was unpaged, so sorting was planned into the app).

- **Every list is paged.** Each endpoint that returns stored records takes `limit` and `offset`.
  `limit` has a default and a maximum, both class constants; a larger value is clamped to the
  maximum, a non-numeric or negative `limit`/`offset` is `422` via `ValidationException`. There
  is no "small list" exception — fixed enumerations that are not rows (status values, config
  options) are the only unpaged arrays.
- **The response says where the page sits.** Next to the rows it carries `total` (rows matching
  the filter, before paging), `limit` (as applied) and `offset`:
  `{"habits": [...], "total": 132, "limit": 50, "offset": 0}`.
- **Sorting is a parameter.** `sort=<field>` ascending, `sort=-<field>` descending, checked
  against a per-endpoint whitelist (`422` otherwise). The default order is documented and ends in
  a unique column (`id`) so pages never overlap or skip a row.
- **Filter, search, count and group in the query.** Each is a parameter resolved in the
  repository's SQL (`where`, `orderBy`, `limit`, `offset`, `count()`), never by `fetchAll()` plus
  PHP array functions — that only moves the client's mistake onto the server.
- **A client need is an API change.** When a screen needs a new order, filter, search, count or
  total, add the parameter or field here. "The list is unpaged / small, so the client can do it
  itself" is never a reason to leave the API unchanged.
- **Existing unpaged lists** get paging the next time the endpoint, or a screen reading it, is
  touched. A default limit cuts off what an old client sees, so the plan names every caller and
  updates it in the same change (a linked todo for a caller in another project).
- **Test it:** one `ApiTestCase` test per list — default limit applied, oversized limit clamped,
  second page via `offset` without overlap, `total` ignores paging, descending sort, unknown
  sort field is `422`.

```php
final class ListQuery
{
    public const DEFAULT_LIMIT = 50;
    public const MAX_LIMIT = 200;

    private function __construct(
        public readonly int $limit,
        public readonly int $offset,
        public readonly string $sortColumn,
        public readonly string $sortDirection,
    ) {}

    public static function fromParams(array $query, array $sortable, string $defaultSort): self
    {
        $limit = filter_var($query['limit'] ?? self::DEFAULT_LIMIT, FILTER_VALIDATE_INT);
        $offset = filter_var($query['offset'] ?? 0, FILTER_VALIDATE_INT);
        if ($limit === false || $limit < 0 || $offset === false || $offset < 0) {
            throw new ValidationException(['limit' => 'Limit and offset must be non-negative integers']);
        }
        $sort = (string) ($query['sort'] ?? $defaultSort);
        $direction = str_starts_with($sort, '-') ? 'DESC' : 'ASC';
        $field = ltrim($sort, '-');
        if (!isset($sortable[$field])) {
            throw new ValidationException(['sort' => 'Unknown sort field']);
        }

        return new self(min($limit, self::MAX_LIMIT), $offset, $sortable[$field], $direction);
    }
}

$list = ListQuery::fromParams($query, ['name' => 'name', 'created' => 'created_at'], 'name');

public function findPage(string $userId, ListQuery $list): array
{
    return $this->select()->where('user_id', $userId)
        ->orderBy($list->sortColumn, $list->sortDirection)->orderBy('id', 'ASC')
        ->limit($list->limit)->offset($list->offset)->fetchAll();
}

public function countFor(string $userId): int
{
    return $this->select()->where('user_id', $userId)->count();
}
```

A project may pick other default/maximum values, but they stay constants on `ListQuery`.

---

## Response Size and Mobile Data (BINDING)

A phone screen that refreshes on a timer downloads every row with every long text field,
unfiltered and unpaginated, and classifies client-side — so the same fat bodies are resent on
every tick, uncompressed, often through several requests where one would do. That is mobile data
the user pays for (tickets-api "high data usage" incident, 2026-09).

- **List endpoints return slim rows.** A list/collection response carries only the fields a list
  tile shows (ids, title, status, timestamps, claim/owner fields); long text (descriptions,
  reports, transcripts, logs) lives only on the detail endpoint. New projects: slim is the list
  default. Existing APIs: add an opt-in `?fields=slim` and keep the default unchanged
  (backwards compatible). Implement it as a separate list serializer (e.g. `toListArray()` /
  a list value object) next to `toArray()`.
- **Filter and bound on the server.** Every list accepts the filters its callers need,
  multi-value as comma-separated (`status=error,answered`). Paging and sorting are defined in
  "List Endpoints: Paging, Sorting, Filtering". Never ship "fetch everything, classify
  client-side".
- **One call per polling tick.** A polling screen reuses the single endpoint for its initial
  data (see "Screen Overview Endpoints") — one call per tick, never N.
- **Conditional GET on the protected group.** A middleware answers an unchanged `GET` with `304`
  and an empty body instead of resending identical JSON:

  ```php
  class ConditionalGetMiddleware implements MiddlewareInterface
  {
      public function process(ServerRequestInterface $request, RequestHandlerInterface $handler): ResponseInterface
      {
          $response = $handler->handle($request);

          if ($request->getMethod() !== 'GET'
              || $response->getStatusCode() !== 200
              || !str_contains($response->getHeaderLine('Content-Type'), 'application/json')) {
              return $response;
          }

          $etag = '"' . sha1((string) $response->getBody()) . '"';
          $response = $response
              ->withHeader('ETag', $etag)
              ->withHeader('Cache-Control', 'private, no-cache');

          if ($this->matches($request->getHeaderLine('If-None-Match'), $etag)) {
              return (new Response(304))
                  ->withHeader('ETag', $etag)
                  ->withHeader('Cache-Control', 'private, no-cache');
          }

          return $response;
      }

      private function matches(string $ifNoneMatch, string $etag): bool
      {
          foreach (explode(',', $ifNoneMatch) as $candidate) {
              $candidate = preg_replace('#^W/#', '', trim($candidate));     // weak prefix
              $candidate = preg_replace('#-gzip("?)$#', '$1', $candidate); // Apache mod_deflate suffix, inside the quotes
              if ($candidate === '*' || $candidate === $etag) {
                  return true;
              }
          }
          return false;
      }
  }
  ```

  Wire it inside the protected group; Slim runs the last-added middleware first, so auth still
  rejects before anything is hashed:

  ```php
  $group->get('/habits', [HabitController::class, 'index'])
      ->add(ConditionalGetMiddleware::class)
      ->add(AuthMiddleware::class);
  ```

  `DeflateAlterETag` cannot be set from `.htaccess`, so the tag is trimmed of the `-gzip` suffix
  Apache appends — the client echoes the tag verbatim.
- **gzip JSON.** `public/.htaccess`:

  ```apache
  <IfModule mod_deflate.c>
      AddOutputFilterByType DEFLATE application/json
  </IfModule>
  ```

  After the first deploy, check the live host (not testable locally — the host may ignore the
  rule): resend a `GET` with `Accept-Encoding: gzip` and expect `Content-Encoding: gzip`, then
  resend it with `If-None-Match: <ETag>` and expect `304` (the two curl lines in
  `## Manual API Testing`).
- **Growing output is read incrementally.** Logs/output that grow while a client polls take an
  offset (`log_offset` in, `log_offset`/`log_length` out) so each poll sends only the new bytes.
- **Images: thumbnails + immutable bytes.** Image file endpoints accept a whitelisted width
  (`?w=160|320|640`, anything else is `422` via the existing `ValidationException` — no new error
  path), build the thumbnail once with GD and cache it on disk, never upscale, delete cached
  thumbnails with the image, and declare `ext-gd` in `composer.json` `require`. Without `w` the
  original bytes are served unchanged.
- **Test it:** `304` on a matching tag (plain, `W/`, `-gzip`); non-`GET`/non-`200` pass through;
  slim rows omit the long fields while the default output is unchanged; a multi-value filter;
  the thumbnail width whitelist.

---

## Authentication
<!-- steps: review, code -->

Exactly one authentication variant applies on top of these shared REST API rules:

- `project_type/rest_api/JWT_AUTH.md` for JWT Bearer tokens.
- `project_type/rest_api/API_KEY_AUTH.md` for static API keys.
- `project_type/rest_api/SESSION_AUTH.md` for PHP sessions with user and machine roles, where an API key guards only health and version checks.

Every variant keeps authentication middleware on the protected route group, sets the `user_id`
and `auth_type` request attributes for authenticated users, and lets controllers read the user ID
through `$this->getUserId($request)`. Return `401` for missing or invalid credentials and `403`
when an authenticated user is not allowed to access a resource, using the standard error body.
Compare admin keys with `hash_equals`; never store or log credentials in plain text.

---

## CORS Middleware
<!-- steps: review, code -->

Handle preflight OPTIONS requests and add CORS headers to all responses:

```php
class CorsMiddleware implements MiddlewareInterface
{
    public function process(ServerRequestInterface $request, RequestHandlerInterface $handler): ResponseInterface
    {
        if ($request->getMethod() === 'OPTIONS') {
            $response = new Response();
            return $this->addCorsHeaders($response);
        }

        $response = $handler->handle($request);
        return $this->addCorsHeaders($response);
    }

    private function addCorsHeaders(ResponseInterface $response): ResponseInterface
    {
        return $response
            ->withHeader('Access-Control-Allow-Origin', '*')
            ->withHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization, X-Requested-With')
            ->withHeader('Access-Control-Allow-Methods', 'GET, POST, PUT, PATCH, DELETE, OPTIONS')
            ->withHeader('Access-Control-Max-Age', '86400');
    }
}
```

---

## Cron Endpoints
<!-- steps: review, code -->

Cron routes live OUTSIDE the AuthMiddleware group. Protect them with a password query
parameter compared via `hash_equals()` against `config['cron_password']`; reject empty or
missing passwords:

```php
private function validateCronPassword(ServerRequestInterface $request): bool
{
    $password = $request->getQueryParams()['password'] ?? '';
    $expected = $this->container->getConfig()['cron_password'] ?? '';
    return $password !== '' && $expected !== '' && hash_equals($expected, $password);
}
```

### Queue + Drain Pattern

Decouple slow side effects (push notifications, emails) from request latency: requests
enqueue rows into a queue entity (e.g. `NotificationQueue`); a cron endpoint drains it:

```
GET /cron/notifications?password=...   →   {"processed": 12, "failed": 0, "cleaned": 3}
```

The drain method processes pending rows, marks failures, and cleans up old entries.

---

## ORM Setup
<!-- steps: review, code -->

`OrmFactory` initializes Cycle ORM with annotation-based schema compilation and `SyncTables` for automatic migration:

```php
class OrmFactory
{
    public const SCHEMA_SYNC_LOCK = '<project>_schema_sync';
    private const SCHEMA_SYNC_LOCK_TIMEOUT_SECONDS = 30;

    private DatabaseConfig $config;
    private string $entityPath;

    public function __construct(DatabaseConfig $config, string $entityPath)
    {
        $this->config = $config;
        $this->entityPath = $entityPath;
    }

    public function getOrm(): ORMInterface
    {
        if ($this->orm === null) {
            $this->orm = new ORM(
                new Factory($this->getDbal()),
                $this->compileSchema()
            );
        }
        return $this->orm;
    }

    private function compileSchema(): Schema
    {
        // Raw statements on purpose: a named lock has no ORM equivalent and is no entity query.
        $database = $this->getDbal()->database();
        $acquired = (int) $database
            ->query('SELECT GET_LOCK(?, ?)', [self::SCHEMA_SYNC_LOCK, self::SCHEMA_SYNC_LOCK_TIMEOUT_SECONDS])
            ->fetchColumn();
        if ($acquired !== 1) {
            throw new \RuntimeException('Schema sync lock not acquired within ' . self::SCHEMA_SYNC_LOCK_TIMEOUT_SECONDS . 's');
        }

        try {
            $finder = (new Finder())->files()->in($this->entityPath)->name('*.php');
            $classLocator = new ClassLocator($finder);

            return new Schema((new Compiler())->compile(new Registry($this->getDbal()), [
                new Generator\ResetTables(),
                new Annotated\Embeddings(new TokenizerEmbeddingLocator($classLocator)),
                new Annotated\Entities(new TokenizerEntityLocator($classLocator)),
                new Annotated\TableInheritance(),
                new Annotated\MergeColumns(),
                new Generator\GenerateRelations(),
                new Generator\GenerateModifiers(),
                new Generator\ValidateEntities(),
                new Generator\RenderTables(),
                new Generator\RenderRelations(),
                new Generator\RenderModifiers(),
                new Annotated\MergeIndexes(),
                new Generator\SyncTables(),      // Auto-creates/updates tables
                new Generator\GenerateTypecast(),
            ]));
        } finally {
            $database->query('SELECT RELEASE_LOCK(?)', [self::SCHEMA_SYNC_LOCK])->fetchColumn();
        }
    }
}
```

`SyncTables` automatically creates and alters database tables to match entity annotations — there
are no migration files. The DDL runs inside whichever request first needs the ORM after a deploy.

### Schema sync on deploy (BINDING)

Two requests in the same second after an upload both diff the old table state and both apply the
change. Cycle suffixes index names with `uniqid()`, so MySQL/MariaDB accepts the second
`CREATE UNIQUE INDEX` as a different index — and from then on **every** request fails in
`SyncTables` with `SyncException: 1061 Duplicate key name` (tickets-api live incident, 2026-09-20).

- **The compile MUST run under a MySQL named lock** (`GET_LOCK` / `finally RELEASE_LOCK`, as
  above), with the table reflection *inside* the lock: the request that waited diffs the state
  the winner left behind and issues no DDL. No lock within the timeout is an exception, never an
  unguarded sync. This is the one sanctioned exception to "No Raw SQL" in `php/APP.md`.
- **Never resolve the ORM eagerly in `Routes.php`.** Add middleware by `::class` string only. An
  exception thrown outside `$app->run()` bypasses Slim's error middleware: empty `500` on every
  route, no CORS headers, nothing in the app log. If eager resolution is unavoidable, wrap app
  creation, route registration and `run()` in a `try/catch` in `index.php` that logs
  `Bootstrap failed` and answers with the standard error body.
- **Test it:** after a compile and after a throwing compile, `SELECT IS_FREE_LOCK(?)` is `1`.
- **Optional — schema file cache.** Cache the compiled schema on disk, keyed on path, mtime and
  size of every entity file; a hit skips tokenizer, table diff, DDL and lock. Keep it OFF wherever
  the database gets swapped under unchanged entity files (local live-DB mirror,
  `APP_ENV=testing`), and delete the cache after restoring a database backup.

Recovery, no deploy needed — find the duplicates, drop one of each pair:

```sql
SELECT table_name, cols, COUNT(*) n, GROUP_CONCAT(index_name) FROM (
  SELECT table_name, index_name, GROUP_CONCAT(column_name ORDER BY seq_in_index) cols
  FROM information_schema.statistics WHERE table_schema = DATABASE()
  GROUP BY table_name, index_name) x
GROUP BY table_name, cols HAVING n > 1;

ALTER TABLE <table> DROP INDEX <one of the two identical index names>;
```

---

## Logging
<!-- steps: review, code -->

Implements the central `Logger` rule from `PHP_RULES.md` as a file-based rotating logger:

- Level filtering from config; daily files `app-YYYY-MM-DD.log`
- `max_files` rotation (delete oldest beyond the cap), checked once per request
- `LOCK_EX` append writes
- Config keys: `logging => ['path' => ..., 'level' => ..., 'max_files' => ...]`

### Domain Log Files

Give a critical subsystem its own structured log file via a dedicated logger class
(e.g. `NotificationLogger` writing `type=... recipients=... status=... reason=...` key=value
lines). One file per subsystem makes monitoring and grepping trivial without wading through
the general application log.

---

## Test Infrastructure
<!-- steps: review, code -->

### Automated Client Test Accounts and Fixtures

Use one local-only `POST /api/v1/demo/seed` call to create or replace a demo account and the sample records its client screenshots need; an existing API may keep its route name. Keep these persistent fixtures separate from disposable users created for each API test.

- The route is off by default (`demo_seed_enabled` in local config), returns the same 404 as an unknown route when off, and is never enabled on a server. Refuse seeding unless the configured API root is loopback.
- Require `admin_password` in the JSON body to match the configured administrator password. Use a reserved machine email (`demo-<uuid>@machine.local` for new APIs) and only the permissions the screenshots need.
- Each seed retires earlier demo accounts (disable them, remove their tokens and files) and touches only their owned records in the local API's own database. Never use production or real-user data; a separate database is not required.
- Return `{"user": {...}, "token": "..."}` with a fresh token each time. Never log the token or store a fixture credential separately.
- Seed fixed, realistic data for every registered screenshot state and serve committed demo assets by relative URL. Add each new screen state to the seed in the same change.
- Document the records and their screenshot purpose per screen in `docs/DEMO_SEED.md`, the endpoint documentation and a Hoppscotch request. Integration tests cover disabled (404), wrong password, non-loopback refusal and replacement on repeat.

The client-side setup is in [Flutter App Rules](../flutter/APP.md) → “Local Demo Accounts and Screenshots”.

### Base Test Class

All API tests extend `ApiTestCase` which bootstraps the Slim app and provides test utilities:

```php
abstract class ApiTestCase extends TestCase
{
    protected App $app;
    protected Container $container;
    protected string $testUserId;
    protected string $testUserEmail;

    /** @var User[] */
    protected array $createdUsers = [];

    protected function setUp(): void
    {
        parent::setUp();

        // Generate unique IDs per test to prevent DB conflicts
        $uniqueId = bin2hex(random_bytes(8));
        $this->testUserId = 'test-user-' . $uniqueId;
        $this->testUserEmail = 'phpunit-' . $uniqueId . '@test.com';

        $baseDir = dirname(__DIR__, 2);
        $this->container = new Container($baseDir);
        $this->cleanupOrphanedTestUsers();

        AppFactory::setContainer($this->container);
        $this->app = AppFactory::create();
        $this->app->addBodyParsingMiddleware();
        $this->app->addRoutingMiddleware();
        $this->app->addErrorMiddleware(true, true, true);

        (require $baseDir . '/src/Config/Routes.php')($this->app);
    }
}
```

### Key Test Utilities

```php
// Create authenticated requests with the credential of the project's auth variant
$request = $this->createAuthenticatedRequest('GET', '/api/v1/habits');

// Create and auto-cleanup database users
$user = $this->createUser($this->testUserId, 'test@example.com');

// Assert JSON response with status code
$body = $this->assertJsonResponse($response, 200);
```

### Multi-User Testing

```php
$otherUserId = 'test-other-' . bin2hex(random_bytes(8));
$otherUser = $this->createUser($otherUserId, 'other@example.com');

$request = $this->createAuthenticatedRequest('GET', '/api/v1/habits', [], $otherUserId);
$response = $this->runRequest($request);
```

### Orphan Cleanup

The base class automatically cleans up test users matching `phpunit%@test.com` pattern in `setUp()`, preventing leftover data from failed test runs.

### Teardown

Users created with `$this->createUser()` are auto-cleaned in `tearDown()`. Other entities (habits, completions, etc.) need manual cleanup:

```php
protected function tearDown(): void
{
    // Clean up custom entities
    if (isset($this->habit)) {
        $this->container->getEntityManager()->delete($this->habit);
        $this->container->getEntityManager()->run();
    }

    parent::tearDown();  // Handles user cleanup
}
```

---

## Required Tools
<!-- steps: review, code -->

Every REST API project must include these batch files in `tools/`:

| File | Purpose |
|------|---------|
| `tools/run_tests.bat` | Run PHPUnit test suite |
| `tools/analyze_code.bat` | Run PHPStan + code analysis |
| `tools/fix_issues.bat` | Auto-fix code style (PHP-CS-Fixer) |

### Post-Implementation Workflow

After implementing any new feature, run these in order:

```bash
# 1. Auto-fix code style
powershell -Command "cd 'tools'; cmd /c '.\fix_issues.bat'"

# 2. Run code analysis
powershell -Command "cd 'tools'; cmd /c '.\analyze_code.bat'"

# 3. Run all tests
powershell -Command "cd 'tools'; cmd /c '.\run_tests.bat'"
```

---

## Manual API Testing
<!-- steps: review, code -->

Set `$AUTH_HEADER` to the authentication header documented by the project's auth variant, then use it for curl testing:

```bash
# Set the authentication header for the chosen variant
# GET request
curl -s -H "$AUTH_HEADER" http://localhost/my-api/api/v1/habits | jq

# gzip + conditional GET on a live host (expect Content-Encoding: gzip, then 304)
curl -s -I -H 'Accept-Encoding: gzip' -H "$AUTH_HEADER" http://localhost/my-api/api/v1/habits
curl -s -I -H "If-None-Match: <ETag>" -H "$AUTH_HEADER" http://localhost/my-api/api/v1/habits

# POST request
curl -s -X POST \
  -H "$AUTH_HEADER" \
  -H "Content-Type: application/json" \
  -d '{"name":"Test Habit"}' \
  http://localhost/my-api/api/v1/habits | jq
```

---

## Endpoint Documentation

Create one markdown file in `docs/endpoints/` **per endpoint**, named `<group>-<action>.md`
(e.g. `habits-create.md`, `habits-week.md`, `feed-mark-read.md`). Update the docs whenever an
endpoint changes.

### README.md Index (mandatory)

`docs/endpoints/README.md` is the entry point. It contains:

- Base URL code block
- Authentication note as defined by the auth variant
- Endpoints grouped by feature, each linking to its file:

```markdown
### Habits
- [GET /habits](habits-index.md) - Get all habits
- [POST /habits](habits-create.md) - Create new habit
- [PATCH /habits/{id}](habits-update.md) - Update habit
```

- HTTP status code table (200/201/204/400/401/404/422/500)

### Per-Endpoint File Format

```markdown
# Get Habits for Week

Retrieve habits with week-specific data for the home screen.

## Endpoint

```
GET /api/v1/habits/week
```

## Authentication

**Required.** Use the authentication header defined by the project's auth variant.

## Query Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| offset | integer | No | Week offset (0 = current, -1 = last week). Default: 0. |

List endpoints document their `fields`, filters, `limit` (default and maximum), `offset`, and
`sort` (allowed fields and the default order) in this table.

### Examples

```
GET /api/v1/habits/week
GET /api/v1/habits/week?offset=-1
```

## Response

### Success (200)

```json
{
    "week_start": "2025-01-06",
    "habits": [
        {"id": 1, "name": ["Morning Run"], "completions": []}
    ]
}
```

### Error (401)

```json
{
    "error": true,
    "message": "Missing or invalid credentials"
}
```
```

---

## Per-Topic Documentation

Each cross-cutting concern gets one markdown doc in `docs/`, kept updated when the concern
changes. Examples:

```
docs/
├── FATAL_ERROR_LOG.md     # Fatal PHP errors before Slim starts
├── TIMEZONE.md            # DATE handling, UTC-noon convention
├── CRON.md                # Cron endpoints, queue drain, scheduling
├── DEEPLINKS.md           # App deep-link URL schemes
├── PHP_ERROR_OUTPUT.md    # Bootstrap error-output guard rationale
└── TRANSLATIONS.md        # Localization workflow
```

---

## API Testing Collection

Include Hoppscotch JSON collection files in `hoppscotch/` — **one collection file per feature
group**, no single big all-endpoints collection:

```
hoppscotch/
├── habits-week.json        # Habit week endpoints
├── feed.json               # Feed endpoints
├── friends.json            # Friends endpoints
├── statistics-week.json    # Statistics endpoints
└── ...                     # One file per feature group
```

### Environment Variables

All requests use Hoppscotch environment variables — never hardcode host or tokens:

```json
{
    "endpoint": "<<baseURL>>api/v1/habits/week",
    "headers": [
        {"key": "<header defined by auth variant>", "value": "<credential variable>", "active": true}
    ]
}
```

Update the matching collection file whenever endpoints are added or changed.

---

## Code Quality

| Tool | Config | Purpose |
|------|--------|---------|
| PHPStan | Level 5 | Static analysis |
| PHP-CS-Fixer | PSR-12 | Code style |
| code_analysis_rules.json | Max 300/500 lines | File length limits |

### code_analysis_rules.json

Place in project root to enforce file length limits:

```json
{
    "max_lines_warning": 300,
    "max_lines_error": 500
}
```
