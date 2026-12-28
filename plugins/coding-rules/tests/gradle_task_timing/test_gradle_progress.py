"""Verify that the collector fixture reports progress during a Gradle invocation."""

import io
import subprocess
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from threading import Event
from unittest.mock import patch

import gradle_progress
import test_collector


class GradleProgressTest(unittest.TestCase):
    def test_flushes_progress_during_gradle_and_preserves_captured_output(self):
        fixture = test_collector.GradleTaskTimingTest()
        fixture.gradle = Path("gradle")
        fixture.gradle_home = "fixture home"
        fixture.root = Path.cwd()
        fixture.report = fixture.root / test_collector.REPORT
        progress = io.StringIO()
        updates_flushed = Event()
        stage = "Gradle tasks copyInput noSource"

        def record_flush():
            if progress.getvalue().count(f"{stage} still running") >= 2:
                updates_flushed.set()

        def finish_gradle(command, **_kwargs):
            self.assertIn(stage, progress.getvalue())
            self.assertTrue(updates_flushed.wait(5), progress.getvalue())
            return subprocess.CompletedProcess(command, 1, "Gradle failure details")

        with (
            redirect_stderr(progress),
            patch.object(progress, "flush", side_effect=record_flush),
            patch.object(gradle_progress, "PROGRESS_INTERVAL_SECONDS", 0.01),
            patch.object(test_collector.subprocess, "run", side_effect=finish_gradle),
        ):
            output = fixture._run_gradle("copyInput", "noSource", exit_code=1)

        self.assertEqual(output, "Gradle failure details")
        self.assertRegex(progress.getvalue(), rf"{stage} still running \(\d+ s\)")
