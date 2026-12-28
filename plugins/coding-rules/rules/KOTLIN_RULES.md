# Version
2

Increase this version number whenever this rule file changes.

# Kotlin Rules (Android / Gradle)

See `COMMON_RULES.md` for rules that apply to all languages.

---

## Build: Gradle Kotlin DSL

Use `*.gradle.kts`; commit the Gradle wrapper (`gradlew`, `gradlew.bat`, and `gradle/wrapper/`). Keep `local.properties` untracked. Declare plugin versions once in the root `plugins {}` block with `apply false`, or in `gradle/libs.versions.toml`; module build files apply plugins without repeating versions.

For JVM 17, configure Kotlin and Java compilation together:

```kotlin
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.library")
}

kotlin {
    compilerOptions { jvmTarget = JvmTarget.fromTarget("17") }
}

android {
    namespace = "com.example.library"
    compileSdk = 36
    defaultConfig { minSdk = 24 }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
```

Match the compile SDK, minimum SDK, Kotlin plugin, and Android Gradle Plugin versions to the project and its consumers.

---

## App Module vs Library Module

- An app applies `com.android.application`, declares `applicationId`, owns the UI and application entry point, and may own app-wide state.
- A library applies `com.android.library`, declares `namespace` and `minSdk`, has no `applicationId` or UI, and owns no global mutable state.
- Keep a library's public API small and document it. Enable `kotlin { explicitApi() }` where practical. Add only dependencies required by the library's contract.
- Pass configuration and collaborators (such as an HTTP client, logger sink, or base URL) through constructors. Do not create hidden clients or mutable singletons.
- A library must build and test on its own, with its own wrapper and `run-gradle.bat`. It must also work as a Git submodule included by an app with `include(":aichatapi")` (use the actual module name).

---

## Kotlin Language

- Prefer `val` and immutable `data class` models. Keep mutable state owned by the smallest responsible object.
- Do not use `!!` unless a one-line comment explains why the value is guaranteed non-null at that point.
- Model result and error variants with `sealed interface` or `sealed class`; make `when` exhaustive and omit `else` for sealed types.
- Use custom exception types for domain errors and catch only the specific exceptions a caller can handle.
- Use extension functions for genuine, reusable operations on a type; do not use them to hide substantial logic or dependencies.
- Do not use `object` singletons for mutable state; inject the owner instead. Do not use `GlobalScope`.

---

## Coroutines

- Make I/O APIs `suspend` when the project uses kotlinx-coroutines. Inject the dispatcher (defaulting to `Dispatchers.IO`) so tests can supply a test dispatcher.
- Give each coroutine scope a clear owner: use `viewModelScope`, `lifecycleScope`, or an injected scope that the owner cancels.
- A library without a coroutines dependency should document that blocking calls must run off the main thread. Do not add kotlinx-coroutines only to wrap blocking calls.

---

## KDoc

Use `/** ... */` KDoc on every public class, function, and property. Reference parameters with `[param]`. One sentence is enough for a simple member.

---

## Logging

Use the centralized `AppLogger` in `AppLogger.kt` from the COMMON_RULES logger table. It wraps `android.util.Log`; a library accepts an injectable sink and defaults to a no-op or `Log` sink so its consumer chooses where logs go. `android.util.Log` throws “not mocked” in local unit tests, so test logging through a fake sink.

---

## Testing

- Put local JVM unit tests in `src/test/` and use JUnit 4. They run without a device. Use `src/androidTest/` only when behavior truly requires Android runtime or hardware.
- Prefer small fakes over mocks for collaborators.
- `android.jar` contains stubs for some APIs, including `org.json`; add the real artifact as `testImplementation` when tests need it. Do not set `unitTests.isReturnDefaultValues = true`, which can hide missing behavior by returning zeros or `null`.
- Show live test progress in every module:

  ```kotlin
  import org.gradle.api.tasks.testing.Test
  import org.gradle.api.tasks.testing.logging.TestExceptionFormat

  tasks.withType<Test>().configureEach {
      testLogging {
          events("passed", "skipped", "failed")
          exceptionFormat = TestExceptionFormat.FULL
      }
  }
  ```

- Run Gradle with `--console=plain` so task and test output streams as readable lines.

---

## Lint and Format

Use the `org.jmailen.kotlinter` Gradle plugin for `lintKotlin` and `formatKotlin`. Run Android Lint with `lintDebug`. Never suppress a finding without a nearby comment explaining why.

---

## Self-Describing Classes

Implement COMMON_RULES “Self-Describing Classes” with an interface that exposes the fields a cross-cutting operation uses:

```kotlin
interface Searchable {
    fun searchableFields(): List<String>
}

data class Article(
    val title: String,
    val summary: String,
) : Searchable {
    override fun searchableFields(): List<String> = listOf(title, summary)
}
```

---

## Required Batch Files

Copy the bundled files from `kotlin_setup_files/`:

- `run-gradle.bat` at the project root invokes the Gradle wrapper and prints a heartbeat every 30 seconds. It requires `JAVA_HOME` to point to JDK 17 or newer; configure that on the machine, never hard-code its path in the repository.
- `tools/gradle-heartbeat.ps1` runs `gradlew.bat`, streams its output, and returns Gradle's exit code.
- `tools/run_tests.bat` runs `testDebugUnitTest --console=plain` across modules that define that task.
- `tools/run_analysis.bat` runs `lintKotlin lintDebug --console=plain`; `lintKotlin` requires the kotlinter plugin above.

When a project already has a working root `run-gradle.bat`, keep it and add only the missing helper and runner files.

### Optional Gradle task timing

Copy the plugin's [`kotlin_setup_files/tools/task_timing.gradle`](kotlin_setup_files/tools/task_timing.gradle)
to `gradle/task_timing.gradle` relative to the consumer's Gradle root. Add this
block once in the root `build.gradle.kts`, after any build directory configuration:

```kotlin
if (providers.environmentVariable("TICKETS_GRADLE_TASK_TIMING").orNull == "1") {
    apply(from = "gradle/task_timing.gradle")
}
```

In Windows Command Prompt at the Gradle root, use the existing `run-gradle.bat`
with your usual tasks. For example, an Android project can run `assembleDebug`.
The child shell scopes the flag to the command and restores the previous value
on exit.

```bat
rem Build with task timing
cmd /d /c "set TICKETS_GRADLE_TASK_TIMING=1&& call run-gradle.bat assembleDebug"
rem Build with timing off
cmd /d /c "set TICKETS_GRADLE_TASK_TIMING=&& call run-gradle.bat assembleDebug"
```

Timing is off unless the flag is exactly `1`. After the command, read
`build/diagnostics/gradle-task-timing.txt`. A custom root build directory moves
the report to `diagnostics/gradle-task-timing.txt` under that directory.
Each report replaces the previous one. Move or remove the previous report
before a timed build so it cannot be mistaken for a fresh result if Gradle
fails before observing any tasks or writing the report. Report-write warnings
leave Gradle's exit status intact.

### Reading the Gradle task timing report

The UTF-8 report is limited to 65,536 bytes and shows up to 20 main-build task
rows, sorted by descending duration with task path as the tie-breaker.
Control characters are replaced with spaces and printed paths are capped
at 512 characters. The totals cover every observed main-build task, including
those omitted from the top list.

| Outcome | Meaning |
| --- | --- |
| `EXECUTED` | Gradle ran the task successfully. This alone cannot establish a cache miss. |
| `UP_TO_DATE` | Gradle kept the existing local outputs. |
| `FROM_CACHE` | Gradle restored the outputs from a build cache. |
| `NO_SOURCE` | Gradle skipped the task because it had no source inputs. |
| `SKIPPED` | Gradle skipped the task for another reason. |
| `FAILED` | The task failed. The report can still include the events seen so far. |
| `UNKNOWN` | Gradle returned an outcome the collector does not recognize. |

The task event window runs from the first observed start to the last observed
finish. Task durations can overlap, so adding them cannot establish build wall
time or the critical path. Configuration, dependency downloads, artifact
transforms, and included-build tasks have no rows. The first timed run can
also include collector startup and script compilation overhead.

The Tickets App debug builds using Gradle 9.3.1 took 25.072 seconds initially
and 8.067 seconds on replay, with zero cache restores in both builds.
Fixture tests cover `FROM_CACHE` reporting. Most of the measured difference
fell outside the observed task window, and the earlier slowdown remains
unexplained.
