"""Executed in a child process by main.py: runs solve(*args) from the algorithm file given as argv[1].

Protocol: JSON {"args": [...]} on stdin, one JSON object on stdout:
  {"ok": bool, "result": ..., "steps": [...], "stdout": "...", "error": "..."}
If solve() is a generator, every yielded dict is a visualizer step; its
`return` value is the result. Each step is snapshotted (JSON round trip) the
moment it is yielded, so later mutation of lists can't rewrite history.
Anything solve() prints is captured and returned as "stdout".
"""
import contextlib
import importlib.util
import inspect
import io
import json
import os
import sys
import traceback

MAX_STEPS = 5000


def snapshot(obj):
    return json.loads(json.dumps(obj, default=repr))


def collect(gen):
    """Drain a generator -> (steps, return value, truncated?)."""
    steps = []
    while True:
        try:
            step = next(gen)
        except StopIteration as stop:
            return steps, stop.value, False
        if len(steps) >= MAX_STEPS:
            gen.close()
            return steps, None, True
        steps.append(snapshot(step))


def main() -> None:
    data = json.load(sys.stdin)
    out = io.StringIO()
    reply = {"steps": []}
    try:
        # Fresh interpreter every run, so edits always apply.
        path = sys.argv[1]
        sys.path.insert(0, os.path.dirname(os.path.abspath(path)))  # sibling helpers
        spec = importlib.util.spec_from_file_location("algo", path)
        algo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(algo)

        with contextlib.redirect_stdout(out):
            result = algo.solve(*data["args"])
            if inspect.isgenerator(result):
                reply["steps"], result, truncated = collect(result)
                reply["truncated"] = truncated
        reply.update(ok=True, result=result)
    except BaseException:
        reply.update(ok=False, error=traceback.format_exc())
    reply["stdout"] = out.getvalue()
    sys.stdout.write(json.dumps(reply, default=repr))


main()
