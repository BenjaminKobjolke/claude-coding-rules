"""Exercise the debug APK wrapper with a Windows batch FVM stand-in."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

WRAPPER = (
    Path(__file__).resolve().parents[2]
    / "rules/flutter_setup_files/tools/build_debug.bat"
)
TIMING_FLAG = "TICKETS_GRADLE_TASK_TIMING"
REPORT = Path("build/diagnostics/gradle-task-timing.txt")
FRESH = "fresh task timing summary"
STALE = "previous task timing summary"
FVM_SHIM = r"""
@echo off
> "%FVM_TEST_RECORD%" echo %*
>> "%FVM_TEST_RECORD%" cd
if exist "build\diagnostics\gradle-task-timing.txt" (
    >> "%FVM_TEST_RECORD%" echo Report existed
)
if "%TICKETS_GRADLE_TASK_TIMING%"=="1" if "%FVM_TEST_WRITE%"=="file" (
    > "build\diagnostics\gradle-task-timing.txt" echo fresh task timing summary
)
if "%FVM_TEST_WRITE%"=="directory" mkdir "build\diagnostics\gradle-task-timing.txt"
exit /b %FVM_TEST_EXIT%
"""
CALLER = r"""
@echo off
set "TIMING_REPORT=caller report"
set "TIMING_READY=caller ready"
set "TIMING_ENABLED=caller enabled"
call "%FVM_TEST_WRAPPER%"
set "WRAPPER_EXIT=%ERRORLEVEL%"
> "%FVM_TEST_PARENT%" cd
>> "%FVM_TEST_PARENT%" echo %TIMING_REPORT%
>> "%FVM_TEST_PARENT%" echo %TIMING_READY%
>> "%FVM_TEST_PARENT%" echo %TIMING_ENABLED%
>> "%FVM_TEST_PARENT%" set TICKETS_GRADLE_TASK_TIMING 2>nul
exit /b %WRAPPER_EXIT%
"""


@unittest.skipUnless(os.name == "nt", "Windows batch wrappers require cmd.exe")
class BuildDebugTest(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory(prefix="debug wrapper ")
        self.addCleanup(workspace.cleanup)
        folder = Path(workspace.name)
        self.root = folder / "checkout with spaces"
        script = self.root / "tools" / WRAPPER.name
        script.parent.mkdir(parents=True)
        shutil.copyfile(WRAPPER, script)
        self.report = self.root / REPORT
        self.report.parent.mkdir(parents=True)
        self.caller = folder / "caller"
        self.caller.mkdir()
        (self.caller / "invoke.bat").write_text(CALLER, encoding="ascii")
        self.shim = self.caller / "fvm.bat"
        self.shim.write_text(FVM_SHIM, encoding="ascii")
        self.record = folder / "fvm-call.txt"
        self.parent = folder / "parent.txt"
        self.environment = os.environ.copy()
        self.environment.update(
            PATH=os.pathsep.join(
                (str(self.caller), str(Path(os.environ["COMSPEC"]).parent))
            ),
            FVM_TEST_WRAPPER=str(script),
            FVM_TEST_RECORD=str(self.record),
            FVM_TEST_PARENT=str(self.parent),
        )

    def _run_wrapper(self, *, flag=None, exit_code=0, report_kind="file"):
        self.record.unlink(missing_ok=True)
        environment = self.environment.copy()
        environment.pop(TIMING_FLAG, None)
        if flag is not None:
            environment[TIMING_FLAG] = flag
        environment.update(FVM_TEST_EXIT=str(exit_code), FVM_TEST_WRITE=report_kind)
        result = subprocess.run(
            [os.environ["COMSPEC"], "/d", "/c", "invoke.bat"],
            cwd=self.caller,
            env=environment,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=10,
            check=False,
        )
        self.assertEqual(result.stderr, "", result.stdout)
        parent_dir, *parent_env = self.parent.read_text().splitlines()
        self.assertEqual(Path(parent_dir), self.caller)
        expected_env = ["caller report", "caller ready", "caller enabled"]
        if flag is not None:
            expected_env.append(f"{TIMING_FLAG}={flag}")
        self.assertEqual(parent_env, expected_env)
        return result

    def test_exact_opt_in_keeps_flutter_arguments_and_runs_from_checkout(self):
        for flag in (None, "0", "01", " 1", "1 ", "1!", "1"):
            with self.subTest(flag=flag):
                self.report.write_text(STALE)
                result = self._run_wrapper(flag=flag)
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertIn("Build successful!", result.stdout)
                args, cwd, *observations = self.record.read_text().splitlines()
                self.assertEqual(args, "flutter build apk --debug")
                self.assertEqual(Path(cwd), self.root)
                self.assertNotIn(STALE, result.stdout)
                if flag == "1":
                    self.assertEqual(observations, [])
                    self.assertIn(FRESH, result.stdout)
                else:
                    self.assertEqual(observations, ["Report existed"])
                    self.assertEqual(self.report.read_text(), STALE)
                    self.assertNotIn(FRESH, result.stdout)

    def test_failed_build_prints_fresh_report_and_maps_exit_to_one(self):
        result = self._run_wrapper(flag="1", exit_code=7)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(FRESH, result.stdout)
        self.assertIn("Build failed!", result.stdout)

    def test_failure_before_tasks_removes_stale_report_and_warns(self):
        self.report.write_text(STALE)
        result = self._run_wrapper(flag="1", exit_code=7, report_kind="missing")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertFalse(self.report.exists())
        self.assertNotIn(STALE, result.stdout)
        self.assertIn("WARNING: No task timing report", result.stdout)

    def test_unclearable_report_preserves_either_build_outcome(self):
        self.report.mkdir()
        unrelated = self.report / "keep.txt"
        unrelated.write_text("unrelated file")
        for exit_code in (0, 7):
            with self.subTest(exit_code=exit_code):
                result = self._run_wrapper(
                    flag="1", exit_code=exit_code, report_kind="missing"
                )
                self.assertEqual(result.returncode, int(exit_code != 0), result.stdout)
                self.assertIn("WARNING: Previous task timing report", result.stdout)
                self.assertEqual(unrelated.read_text(), "unrelated file")

    def test_missing_or_unreadable_report_preserves_success(self):
        result = self._run_wrapper(flag="1", report_kind="missing")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("WARNING: No task timing report", result.stdout)
        result = self._run_wrapper(flag="1", report_kind="directory")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("WARNING: Task timing report could not be read", result.stdout)

    def test_missing_fvm_returns_failure_without_running_build(self):
        self.shim.unlink()
        result = self._run_wrapper(flag="1")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("FVM is not installed or not in PATH", result.stdout)
        self.assertFalse(self.record.exists())


if __name__ == "__main__":
    unittest.main()
