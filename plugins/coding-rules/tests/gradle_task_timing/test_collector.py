"""Verify the task timing collector using the locally cached Gradle distribution."""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from gradle_progress import gradle_progress

GRADLE_VERSION = "9.3.1"
GRADLE_OVERRIDE = "GRADLE_TASK_TIMING_TEST_GRADLE"
COLLECTOR = Path(__file__).resolve().parents[2] / (
    "rules/kotlin_setup_files/tools/task_timing.gradle"
)
TIMING_FLAG = "TICKETS_GRADLE_TASK_TIMING"
REPORT = Path("diagnostics/gradle-task-timing.txt")
INPUT_CONTENT = "fixture-input-content"
FAILURE_MESSAGE = "fixture-failure-detail"
OUTCOMES = (
    "FROM_CACHE",
    "UP_TO_DATE",
    "EXECUTED",
    "NO_SOURCE",
    "SKIPPED",
    "FAILED",
    "UNKNOWN",
)
TASK_TIMING_GUARD = """
if (providers.environmentVariable("TICKETS_GRADLE_TASK_TIMING").orNull == "1") {
    apply(from = "gradle/task_timing.gradle")
}
"""
FLUTTER_BUILD_DIR = """
val newBuildDir = rootProject.layout.buildDirectory.dir("../../build").get()
rootProject.layout.buildDirectory.value(newBuildDir)
"""
BUILD_SCRIPT = f"""
apply(from = "fixture-tasks.gradle")
{TASK_TIMING_GUARD}
"""

FIXTURE_TASKS = """
tasks.register('copyInput', Copy) {
    from 'input.txt'
    into layout.buildDirectory.dir('copied')
    outputs.cacheIf { true }
}
tasks.register('noSource', Copy) {
    from 'missing.txt'
    into layout.buildDirectory.dir('empty')
}
tasks.register('skipped') {
    onlyIf { false }
    doLast { throw new GradleException('This task should be skipped') }
}
tasks.register('failure') {
    dependsOn 'copyInput'
    doLast { throw new GradleException('fixture-failure-detail') }
}
tasks.register('many') {
    dependsOn gradle.includedBuild('included').task(':includedWork')
    dependsOn ':child:childWork'
}
(1..26).reverseEach { number ->
    def candidate = tasks.register("candidate${number}") {
        onlyIf { false }
        doLast {}
    }
    tasks.named('many') { dependsOn candidate }
}
def longTask = tasks.register('unicode\\t' + ('界' * 520)) {
    doLast { Thread.sleep(100) }
}
tasks.named('many') { dependsOn longTask }
// Only synthetic events guarantee equal durations; the later path arrives first.
tasks.register('equalDurations') {
    doLast {
        def timing = gradle.sharedServices.registrations.gradleTaskTiming.service
        [b: 'SKIPPED', a: 'NO-SOURCE'].each { suffix, message ->
            def times = [getStartTime: { 0L }, getEndTime: { 5L }]
            def result = (times + [getSkipMessage: { message }]) as
                org.gradle.tooling.events.task.TaskSkippedResult
            def task = [getTaskPath: { ':' + 'z' * 520 + suffix }] as
                org.gradle.tooling.events.task.TaskOperationDescriptor
            timing.get().onFinish([getDescriptor: { task }, getResult: { result }] as
                org.gradle.tooling.events.task.TaskFinishEvent)
        }
    }
}
"""


def find_gradle():
    distribution = f"gradle-{GRADLE_VERSION}"
    override = os.environ.get(GRADLE_OVERRIDE)
    if override:
        launcher = Path(override).expanduser().resolve()
        if launcher.is_file():
            return launcher
        raise FileNotFoundError(
            f"{GRADLE_OVERRIDE} must point to a Gradle launcher file"
        )

    cache = Path(os.environ.get("GRADLE_USER_HOME") or Path.home() / ".gradle")
    executable = "gradle.bat" if os.name == "nt" else "gradle"
    for flavor in ("all", "bin"):
        archive = f"{distribution}-{flavor}"
        for installed in (cache / "wrapper/dists" / archive).glob(
            f"*/{archive}.zip.ok"
        ):
            launcher = installed.parent / distribution / "bin" / executable
            if launcher.is_file():
                return launcher.resolve()
    raise FileNotFoundError(
        f"Cache a complete Gradle {GRADLE_VERSION} wrapper distribution "
        f"or set {GRADLE_OVERRIDE}"
    )


class GradleTaskTimingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gradle = find_gradle()
        gradle_home = tempfile.TemporaryDirectory(prefix="timing gradle home ")
        cls.addClassCleanup(gradle_home.cleanup)
        cls.gradle_home = gradle_home.name

    def _create_consumer(self, *, flutter=False):
        workspace = tempfile.TemporaryDirectory(prefix="gradle task timing ")
        self.addCleanup(workspace.cleanup)
        consumer = Path(workspace.name)
        self.root = consumer / "android" if flutter else consumer
        self.build_dir = consumer / "build"
        self.report = self.build_dir / REPORT
        (self.root / "gradle").mkdir(parents=True)
        shutil.copyfile(COLLECTOR, self.root / "gradle" / COLLECTOR.name)
        (self.root / "settings.gradle").write_text(
            "rootProject.name = 'timing-fixture'\n"
            "includeBuild('included')\n"
            "include('child')\n"
            "buildCache { local { directory = file('fixture-cache') } }\n",
            encoding="utf-8",
        )
        layout = FLUTTER_BUILD_DIR if flutter else ""
        (self.root / "build.gradle.kts").write_text(
            layout + BUILD_SCRIPT, encoding="utf-8"
        )
        (self.root / "fixture-tasks.gradle").write_text(FIXTURE_TASKS, encoding="utf-8")
        (self.root / "input.txt").write_text(INPUT_CONTENT, encoding="utf-8")
        included = self.root / "included"
        included.mkdir()
        (included / "settings.gradle").write_text("rootProject.name = 'included'\n")
        (included / "build.gradle").write_text(
            "tasks.register('includedWork') { doLast { Thread.sleep(100) } }\n"
        )
        child = self.root / "child"
        child.mkdir()
        (child / "build.gradle").write_text(
            "tasks.register('childWork') { doLast { Thread.sleep(100) } }\n"
        )

    def _run_gradle(self, *tasks, flag="1", exit_code=0):
        environment = os.environ.copy()
        environment["GRADLE_USER_HOME"] = self.gradle_home
        environment["GRADLE_OPTS"] = "-Dorg.gradle.native=false"
        environment.pop(TIMING_FLAG, None)
        if flag is not None:
            environment[TIMING_FLAG] = flag
        invocation = [str(self.gradle)]
        if os.name == "nt":
            invocation = [environment["COMSPEC"], "/d", "/c", "call", str(self.gradle)]
        flags = ["--offline", "--build-cache", "--no-daemon", "--no-watch-fs"]
        with gradle_progress(f"Gradle tasks {' '.join(tasks)}"):
            result = subprocess.run(
                [*invocation, *flags, "--console=plain", *tasks],
                cwd=self.root,
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                encoding="utf-8",
                errors="replace",
                timeout=120,  # Fresh user homes compile the Kotlin DSL offline.
            )
        self.assertEqual(result.returncode, exit_code, result.stdout)
        if flag == "1" and not self.report.is_dir():
            self.assertNotIn("Task timing: report could not be written.", result.stdout)
        return result.stdout

    def _read_report(self):
        self.assertTrue(self.report.is_file(), "No task timing report")
        data = self.report.read_bytes()
        self.assertLessEqual(len(data), 65536)
        report = data.decode("utf-8")
        banner = f"Gradle task timing ({GRADLE_VERSION})\n"
        self.assertTrue(report.startswith(banner), report)
        lines = report.splitlines()
        header_index = lines.index("duration_ms\toutcome\ttask_path")
        matches = re.findall(r"(\w+)=(\d+)", report)
        counts = {name: int(count) for name, count in matches}
        self.assertEqual(tuple(counts), OUTCOMES)
        self.assertIn(f"top 20 of {sum(counts.values())}", report)
        self.assertRegex(report, r"Task event window ms: \d+")
        rows = []
        for line in lines[header_index + 1 :]:
            duration, outcome, path = line.split("\t")
            self.assertIn(outcome, OUTCOMES)
            self.assertGreaterEqual(int(duration), 0)
            self.assertLessEqual(len(path), 512)
            self.assertIsNone(re.search(r"[\x00-\x1f\x7f]", path))
            rows.append((int(duration), outcome, path))
        for value in (
            str(self.root),
            self.gradle_home,
            TIMING_FLAG,
            INPUT_CONTENT,
            FAILURE_MESSAGE,
        ):
            self.assertNotIn(value, report)
        return counts, rows

    def test_execution_reuse_and_partial_summary_on_failure(self):
        self._create_consumer()
        tasks = ("copyInput", "noSource", "skipped")
        self._run_gradle(*tasks)
        _, rows = self._read_report()
        outcomes = {path: outcome for _, outcome, path in rows}
        expected = {
            ":copyInput": "EXECUTED",
            ":noSource": "NO_SOURCE",
            ":skipped": "SKIPPED",
        }
        self.assertEqual(outcomes, expected)
        self._run_gradle(*tasks)
        counts, _ = self._read_report()
        self.assertEqual(counts["UP_TO_DATE"], 1)
        copied_input = self.build_dir / "copied/input.txt"
        copied_input.unlink()
        self._run_gradle(*tasks)
        counts, _ = self._read_report()
        self.assertEqual(counts["FROM_CACHE"], 1)
        self.assertEqual(copied_input.read_text(), INPUT_CONTENT)
        output = self._run_gradle("failure", exit_code=1)
        self.assertIn(FAILURE_MESSAGE, output)
        counts, rows = self._read_report()
        self.assertEqual(counts["FAILED"], 1)
        self.assertEqual(counts["UP_TO_DATE"], 1)
        outcomes = {path: outcome for _, outcome, path in rows}
        self.assertEqual(outcomes[":failure"], "FAILED")

    def test_bounded_ordered_summary_excludes_included_build_tasks(self):
        self._create_consumer()
        output = self._run_gradle("many")
        self.assertIn(":included:includedWork", output)
        counts, rows = self._read_report()
        self.assertEqual(len(rows), 20)
        self.assertEqual(counts["SKIPPED"], 26)
        self.assertEqual(sum(counts.values()), 29)
        self.assertIn(":child:childWork", [path for _, _, path in rows])
        self.assertEqual(rows, sorted(rows, key=lambda row: (-row[0], row[2])))
        self.assertTrue(any(path == ":unicode " + "界" * 503 for _, _, path in rows))

    def test_equal_durations_are_ordered_by_the_untruncated_path(self):
        self._create_consumer()
        self._run_gradle("equalDurations")
        _, rows = self._read_report()
        path = ":" + "z" * 511
        # The outcome distinguishes "a" from "b", which share the same printed path.
        rows = [row for row in rows if row[2] == path]
        self.assertEqual(rows, [(5, "NO_SOURCE", path), (5, "SKIPPED", path)])

    def test_opt_out_does_not_create_report(self):
        self._create_consumer()
        for flag in (None, "0", "01", "1 "):
            with self.subTest(flag=flag):
                self._run_gradle("copyInput", flag=flag)
                self.assertFalse(self.report.exists())

    def test_flutter_layout_writes_to_the_consumer_build_directory(self):
        self._create_consumer(flutter=True)
        self._run_gradle("copyInput")
        _, rows = self._read_report()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1:], ("EXECUTED", ":copyInput"))
        self.assertFalse((self.root / "build" / REPORT).exists())

    def test_report_write_failure_warns_and_preserves_either_build_outcome(self):
        self._create_consumer()
        self.report.mkdir(parents=True)
        for task, exit_code in (("copyInput", 0), ("failure", 1)):
            with self.subTest(task=task):
                output = self._run_gradle(task, exit_code=exit_code)
                self.assertIn("Task timing: report could not be written.", output)
                self.assertTrue(self.report.is_dir())


if __name__ == "__main__":
    unittest.main()
