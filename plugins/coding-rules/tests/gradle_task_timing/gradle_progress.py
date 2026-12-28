"""Report fixture progress while Gradle output is captured for assertions."""

import sys
from contextlib import contextmanager
from threading import Event, Thread
from time import monotonic

PROGRESS_INTERVAL_SECONDS = 30


@contextmanager
def gradle_progress(stage):
    stream = sys.stderr
    done = Event()
    started = monotonic()

    def report_wait():
        while not done.wait(PROGRESS_INTERVAL_SECONDS):
            elapsed = monotonic() - started
            print(f"{stage} still running ({elapsed:.0f} s)", file=stream, flush=True)

    # unittest writes its verbose test name without a trailing newline.
    print(f"\n{stage}", file=stream, flush=True)
    reporter = Thread(target=report_wait)
    reporter.start()
    try:
        yield
    finally:
        done.set()
        reporter.join()
