#!/usr/bin/env python3
"""Load the lessons a task must respect, then decide whether the task may be called done.

    python feedback_gate.py load LESSONS.jsonl --scope SCOPE [--scope SCOPE ...]
    python feedback_gate.py hash FILE [FILE ...]
    python feedback_gate.py gate TASK.json --lessons LESSONS.jsonl [--run]

Commands stored in the task and lesson files are executed only with --run. Read them first.
Exit codes: 0 READY, 10 HOLD (repair and try again), 11 STOP (a person is needed), 1 bad input.
Standard library only, no network, no model.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

READY, HOLD, STOP, BAD = 0, 10, 11, 1
LESSON_KEYS = ("id", "scope", "rule", "evidence")


class BadInput(Exception):
    pass


def text(x):
    return isinstance(x, str) and bool(x.strip())


def norm(x):
    return " ".join(x.split()).casefold() if isinstance(x, str) else ""


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_command(value, where):
    if not (isinstance(value, list) and value and all(text(a) for a in value)):
        raise BadInput(f"{where} must be a non-empty list of strings, one per argument")


def read_lessons(path):
    lessons, seen = [], set()
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        where = f"{path}:{n}"
        try:
            item = json.loads(line)
        except ValueError as err:
            raise BadInput(f"{where}: not JSON ({err})")
        if not isinstance(item, dict):
            raise BadInput(f"{where}: a lesson must be an object")
        for key in LESSON_KEYS:
            if not text(item.get(key)):
                raise BadInput(f"{where}: missing {key}")
        if norm(item["id"]) in seen:
            raise BadInput(f"{where}: duplicate lesson id {item['id']}")
        seen.add(norm(item["id"]))
        for key in ("check", "control"):
            if key in item:
                check_command(item[key], f"{where}: {key}")
        if "control" in item and "check" not in item:
            raise BadInput(f"{where}: a control needs a check")
        if "retired" in item and not text(item["retired"]):
            raise BadInput(f"{where}: retired must say who retired it and why")
        lessons.append(item)
    return lessons


def applicable(lessons, scopes):
    wanted = {norm(s) for s in scopes} | {"all"}
    return [x for x in lessons if not x.get("retired") and norm(x["scope"]) in wanted]


def execute(command, folder, timeout):
    """(exit code or None, last output line)."""
    command = [sys.executable if a == "{python}" else a for a in command]
    try:
        p = subprocess.run(command, cwd=str(folder), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, f"timed out after {timeout}s"
    except OSError as err:
        return None, f"could not start: {err}"
    lines = p.stdout.decode("utf-8", "replace").strip().splitlines()
    return p.returncode, lines[-1][:200] if lines else ""


def read_task(path):
    try:
        task = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as err:
        raise BadInput(f"{path}: not JSON ({err})")
    if not isinstance(task, dict):
        raise BadInput(f"{path}: the task must be an object")
    for key in ("task", "outcome", "builder"):
        if not text(task.get(key)):
            raise BadInput(f"{path}: missing {key}")
    for key in ("scopes", "files", "checks"):
        if not (isinstance(task.get(key), list) and task[key]):
            raise BadInput(f"{path}: {key} must be a non-empty list")
    if not all(text(s) for s in task["scopes"]):
        raise BadInput(f"{path}: every scope must be text")
    if not all(isinstance(f, dict) and text(f.get("path")) and text(f.get("sha256")) for f in task["files"]):
        raise BadInput(f"{path}: every file needs a path and a sha256")
    for key in ("round", "max_rounds"):
        value = task.get(key, 1 if key == "round" else 3)
        if type(value) is not int or value < 1:
            raise BadInput(f"{path}: {key} must be a whole number from 1")
    if not isinstance(task.get("gaps", []), list) or not all(
            isinstance(g, dict) and text(g.get("what")) and text(g.get("needs")) for g in task.get("gaps", [])):
        raise BadInput(f"{path}: every gap needs what and needs")
    ids = set()
    for c in task["checks"]:
        if not (isinstance(c, dict) and text(c.get("id")) and text(c.get("claim"))):
            raise BadInput(f"{path}: every check needs an id and a claim")
        if norm(c["id"]) in ids:
            raise BadInput(f"{path}: duplicate check id {c['id']}")
        ids.add(norm(c["id"]))
        for key in ("check", "control"):
            if key in c:
                check_command(c[key], f"{path}: {c['id']} {key}")
        if "control" in c and "check" not in c:
            raise BadInput(f"{path}: {c['id']} has a control but no check")
    return task


def confirmed(entry, label, reviewer, revision, need):
    """A result nobody can rerun needs two separate written results, on this exact revision."""
    for who in ("builder", "reviewer"):
        r = entry.get(who)
        r = r if isinstance(r, dict) else {}
        need(r.get("result") == "pass", f"{label}: {who} result is {r.get('result') or 'missing'}")
        need(text(r.get("evidence")), f"{label}: {who} gave no evidence")
        need(r.get("revision") == revision, f"{label}: {who} result is for another version")


def revision_of(files):
    """One id for the exact set of files, so a result can be tied to it."""
    rows = sorted(f"{f['path']}\0{f['sha256']}" for f in files)
    return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()[:16]


def gate(task, lessons, folder, run=False, timeout=600):
    problems, ran = [], []

    def need(ok, message):
        if not ok:
            problems.append(message)

    for f in task["files"]:
        path = folder / f["path"]
        if not path.is_file():
            need(False, f"file missing: {f['path']}")
        else:
            need(sha256(path) == f["sha256"], f"file changed since it was recorded: {f['path']}")
    revision = revision_of(task["files"])

    review = task.get("review")
    review = review if isinstance(review, dict) else {}
    reviewer = review.get("reviewer")
    need(text(reviewer), "no reviewer")
    need(not text(reviewer) or norm(reviewer) != norm(task["builder"]), "the reviewer is the builder")
    need(review.get("revision") == revision, f"the review is not for this version (revision {revision})")
    need(review.get("verdict") == "pass", f"review verdict is {review.get('verdict') or 'missing'}")
    need(review.get("disagreements", []) == [], "the reviewer has open disagreements")

    results = task.get("lesson_results", {})
    results = results if isinstance(results, dict) else {}
    due = applicable(lessons, task["scopes"])
    entries = [(c["id"], c, c) for c in task["checks"]]
    entries += [(f"lesson {x['id']}", x, results.get(x["id"]) or {}) for x in due]
    for label, source, result in entries:
        if "check" not in source:
            confirmed(result if isinstance(result, dict) else {}, label, reviewer, revision, need)
        elif not run:
            need(False, f"{label}: has a command that was not rerun (use --run)")
        else:
            code, last = execute(source["check"], folder, timeout)
            ran.append({"id": label, "exit": code, "output": last})
            need(code == 0, f"{label}: failed with exit {code}: {last}")
            if "control" in source:
                code, last = execute(source["control"], folder, timeout)
                ran.append({"id": f"{label} (control)", "exit": code, "output": last})
                # Exactly 1: a missing file or a crash (2, 126, 127) must not count as catching the bug.
                need(code == 1, f"{label}: the control should fail with exit 1 and gave {code}, "
                                "so this check does not prove it catches the old mistake")
    if run:
        # A command must not have changed what it was checking.
        for f in task["files"]:
            path = folder / f["path"]
            if path.is_file() and sha256(path) != f["sha256"]:
                need(False, f"file changed while the checks ran: {f['path']}")

    gaps = [g for g in task.get("gaps", []) if g.get("blocks", True)]
    stop = [f"{g['what']}: needs {g['needs']}" for g in gaps]
    this, most = task.get("round", 1), task.get("max_rounds", 3)
    if this > most or (problems and this == most):
        stop.append(f"round {this} of {most} used")
    verdict = "STOP" if stop else "HOLD" if problems else "READY"
    return {"verdict": verdict, "revision": revision, "round": f"{this} of {most}",
            "lessons_loaded": [x["id"] for x in due],
            "lessons_not_loaded": [f"{x['id']} ({'retired: ' + x['retired'] if x.get('retired') else x['scope']})"
                                   for x in lessons if x not in due],
            "problems": problems, "needs_a_person": stop,
            "known_gaps": [g["what"] for g in task.get("gaps", []) if not g.get("blocks", True)],
            "ran": ran}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("load", help="print the lessons that apply")
    p.add_argument("lessons")
    p.add_argument("--scope", action="append", default=[])
    p = sub.add_parser("hash", help="print files entries for the task record")
    p.add_argument("file", nargs="+")
    p = sub.add_parser("gate", help="decide READY, HOLD or STOP")
    p.add_argument("task")
    p.add_argument("--lessons", required=True)
    p.add_argument("--run", action="store_true", help="execute the stored commands")
    p.add_argument("--timeout", type=int, default=600, help="seconds per command")
    a = ap.parse_args(argv)
    try:
        if a.mode == "load":
            due = applicable(read_lessons(a.lessons), a.scope)
            print(json.dumps(due, indent=2, ensure_ascii=False))
            return READY
        if a.mode == "hash":
            files = [{"path": f, "sha256": sha256(f)} for f in a.file]
            print(json.dumps({"files": files, "revision": revision_of(files)}, indent=2))
            return READY
        task = read_task(a.task)
        out = gate(task, read_lessons(a.lessons), Path(a.task).resolve().parent, a.run, a.timeout)
    except (BadInput, OSError, UnicodeDecodeError) as err:
        print(f"bad input: {err}", file=sys.stderr)
        return BAD
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return {"READY": READY, "HOLD": HOLD, "STOP": STOP}[out["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
