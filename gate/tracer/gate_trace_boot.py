"""v4 execution tracer (JUDGE4.md, stage 2 labels, as amended). In a throwaway container it is imported at every
Python startup by a gate_trace.pth file in site-packages, so a command that sets its own PYTHONPATH is still traced.

Reads its configuration from $GATE_TRACE_CONFIG (default /tmp/gate_trace/config.json):
  {"root": "/testbed/", "changed_lines": {"relative/path.py": [line, ...]}}
and writes marker files next to it the first time each event happens in a process (so forked workers and processes
that leave through os._exit are still counted):
  loaded.<pid>   the tracer ran in this process
  test.<pid>     a function named test* ran, defined in a test file (basename test_*.py, *_test.py or tests.py) that is
                 not part of an installed package or the standard library (temporary test files count), or pytest
                 called a test function (its pytest_pyfunc_call hook ran: explicitly passed files with other names)
  changed.<pid>  a line added or modified by the patch ran inside a function body (definitions executed at import
                 time, at module or class level, do not count)
Kept compatible with old Pythons (no f-strings). Tracing stops in a thread once both events have been seen.
"""

import json
import os
import sys
import threading

CO_OPTIMIZED = 0x0001


def _install(config_path):
    with open(config_path) as handle:
        config = json.load(handle)
    out = os.path.dirname(config_path)
    root = config.get("root", "/testbed/")
    if not root.endswith("/"):
        root += "/"
    changed = dict((path, set(lines)) for path, lines in config.get("changed_lines", {}).items())
    installed = tuple(p for p in (os.path.dirname(os.__file__),) if p)
    seen = {"test": False, "changed": False}
    test_file = {}

    def mark(kind, detail):
        seen[kind] = True
        try:
            with open(os.path.join(out, "%s.%d" % (kind, os.getpid())), "w") as handle:
                handle.write(detail)
        except Exception:
            pass

    def is_test_file(filename):
        if "site-packages" in filename or "dist-packages" in filename or filename.startswith(installed):
            return False
        base = os.path.basename(filename)
        return base.startswith("test_") and base.endswith(".py") or base.endswith("_test.py") or base == "tests.py"

    def done():
        return seen["test"] and (seen["changed"] or not changed)

    def local(lines, rel):
        def trace_lines(frame, event, arg):
            if seen["changed"]:
                return None
            if event == "line" and frame.f_lineno in lines:
                mark("changed", "%s:%d" % (rel, frame.f_lineno))
                return None
            return trace_lines
        return trace_lines

    def trace(frame, event, arg):
        if event != "call":
            return None
        code = frame.f_code
        filename = code.co_filename
        if not seen["test"] and code.co_name.startswith("test"):
            flag = test_file.get(filename)
            if flag is None:
                flag = test_file[filename] = is_test_file(filename)
            if flag:
                mark("test", filename + "::" + code.co_name)
        if not seen["test"] and code.co_name == "pytest_pyfunc_call" and filename.endswith("_pytest/python.py"):
            mark("test", "pytest_pyfunc_call:" + str(frame.f_locals.get("pyfuncitem", ""))[:200])
        if done():
            sys.settrace(None)
            return None
        if seen["changed"] or not filename.startswith(root) or not code.co_flags & CO_OPTIMIZED:
            return None
        rel = filename[len(root):]
        lines = changed.get(rel)
        if not lines:
            return None
        if frame.f_lineno in lines:                     # a changed def line: calling the function uses it
            mark("changed", "%s:%d" % (rel, frame.f_lineno))
            return None
        return local(lines, rel)

    mark("loaded", sys.version.split()[0])
    sys.settrace(trace)
    threading.settrace(trace)


_CONFIG = os.environ.get("GATE_TRACE_CONFIG", "/tmp/gate_trace/config.json")
if os.path.exists(_CONFIG):
    try:
        _install(_CONFIG)
    except Exception:
        pass
