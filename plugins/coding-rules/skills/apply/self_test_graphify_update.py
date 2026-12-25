"""Self-tests for the exit code and output of the graphify_update.bat template."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

TEMPLATE = "rules/implementation_flow_addons/graphify_update.bat"
LAUNCH = '"%GRAPHIFY%" '
STUB_LAUNCH = "cmd.exe /d /c call tools\\stub.cmd "
COMMANDS = ("update", "god-nodes", "query")
CRASH = -1073741819  # access violation: negative, so `if errorlevel 1` misses it
GRAPH = json.dumps({"directed": True, "nodes": [1, 2]})
BROKEN_GRAPH = "[]"
QUERY = '"What are the main modules and how do they connect?" --context call'

STUB = """@echo off
setlocal enabledelayedexpansion
echo stub [%GRAPHIFY_OUT%] %*
set "CODE=!STUB_EXIT_%~1!"
if not "!CODE!"=="0" >&2 echo stub error %~1
exit !CODE!
"""

# Runs the helper from another folder and shows what it leaves behind.
CALLER = """@echo off
call "{helper}"
set "RC=%ERRORLEVEL%"
echo caller cwd [%CD%]
echo caller env [%CODE_DIR%%GRAPHIFY%%GRAPHIFY_OUT%%GPY%%GPY2%%RESULT%]
exit /b %RC%
"""


def _build_project(root, template, graph, marker):
    (root / "tools").mkdir(parents=True)
    (root / "graphify-out").mkdir()
    helper = root / "tools" / "graphify_update.bat"
    helper.write_text(template.replace(LAUNCH, STUB_LAUNCH), encoding="utf-8")
    (root / "tools" / "stub.cmd").write_text(STUB, encoding="utf-8")
    if graph is not None:
        (root / "graphify-out" / "graph.json").write_text(graph, encoding="utf-8")
    if marker:
        (root / "graphify-out" / ".graphify_python").write_text(
            sys.executable + "\n", encoding="oem")
    return helper


def _run_helper(base, helper, on_path, failures):
    elsewhere = base / "other folder"
    elsewhere.mkdir()
    caller = elsewhere / "caller.bat"
    caller.write_text(CALLER.format(helper=helper), encoding="oem")
    launcher_dir = base / "bin"
    launcher_dir.mkdir()
    if on_path:
        (launcher_dir / "graphify.cmd").write_text("@exit /b 99\n", encoding="utf-8")

    # A real graphify on the developer's PATH must not leak into the fixtures.
    env = {key: value for key, value in os.environ.items() if key.upper() not in (
        "PATH", "CODE_DIR", "GRAPHIFY", "GRAPHIFY_OUT", "GPY", "GPY2", "RESULT")}
    env["PATH"] = f"{Path(os.environ['SystemRoot']) / 'System32'};{launcher_dir}"
    env.update({f"STUB_EXIT_{name}": str(failures.get(name, 0)) for name in COMMANDS})
    return subprocess.run(
        ["cmd.exe", "/d", "/c", f".\\{caller.name}"], cwd=elsewhere, env=env,
        stdin=subprocess.DEVNULL, capture_output=True, encoding="oem", timeout=60,
    )


def _expected_stdout(root, elsewhere, graph, marker, on_path):
    stub = f"stub [{root}\\graphify-out] "
    caller = [f"caller cwd [{elsewhere}]", "caller env []"]
    if not (marker or on_path):
        return [
            "ERROR: graphify not on PATH and no graphify-out\\.graphify_python found.",
            "Build the graph once in Claude:  /graphify lib --directed", *caller]
    lines = [
        "=== [1/2] live-graph AST refresh (no LLM) : lib ===",
        f'{stub}update "{root}\\lib"',
        "",
        "=== [2/2] smoke test: live root graph ===",
    ]
    if graph is None:
        return [
            *lines, "ERROR: graphify-out\\graph.json not found.",
            "Build it in Claude:  /graphify lib --directed", *caller]
    if marker and graph == GRAPH:
        lines.append("directed: True   nodes: 2")
    return [
        *lines, "",
        "--- god nodes (top 5) ---", f"{stub}god-nodes --top 5", "",
        "--- sample query ---", f"{stub}query {QUERY}", *caller]


def _check(template, code, failures=None, graph=GRAPH, marker=True, on_path=True):
    failures = failures or {}
    case = (failures, graph, marker, on_path)
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp).resolve()
        root = base / "my project"
        helper = _build_project(root, template, graph, marker)
        result = _run_helper(base, helper, on_path, failures)
        stdout = _expected_stdout(
            root, base / "other folder", graph, marker, on_path)

    assert result.stdout.splitlines() == stdout, (case, result.stdout)
    errors = result.stderr.splitlines()
    if graph == BROKEN_GRAPH and marker:
        # The traceback layout differs between Python versions; its last line does not.
        first = errors.index("Traceback (most recent call last):")
        last = errors.index("AttributeError: 'list' object has no attribute 'get'")
        del errors[first:last + 1]
    assert errors == [
        f"stub error {name}" for name in COMMANDS if name in failures], (case, errors)
    assert result.returncode == code, (case, result.returncode)


def self_test(shipped_root):
    if os.name != "nt":
        print("skipped: the graphify_update.bat self-tests need Windows")
        return
    template = (shipped_root / TEMPLATE).read_text(encoding="utf-8")
    assert template.count(LAUNCH) == len(COMMANDS), "stand-ins miss a graphify call"

    _check(template, 0)
    for name in COMMANDS:
        _check(template, 1, {name: 3})
    _check(template, 1, {"update": CRASH})
    _check(template, 1, graph=BROKEN_GRAPH)
    _check(template, 1, {"update": 2, "query": 5}, graph=BROKEN_GRAPH)

    # Launcher derived from the saved interpreter instead of PATH.
    _check(template, 0, on_path=False)
    # Without the saved interpreter the graph report is skipped, broken graph or not.
    _check(template, 0, marker=False, graph=BROKEN_GRAPH)
    _check(template, 1, {"god-nodes": 1}, marker=False)

    _check(template, 1, graph=None, marker=False)
    _check(template, 1, marker=False, on_path=False)
