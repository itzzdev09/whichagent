"""The .whichagent/ directory: tasks, results and run logs, kept as append-only JSONL so every command can resume."""
import json
import re
from pathlib import Path


def state(root):
    """.whichagent/ in the repo, created with a .gitignore that keeps it out of git."""
    d = Path(root) / ".whichagent"
    if not d.exists():
        d.mkdir(exist_ok=True)  # worker threads can get here at the same time
        (d / ".gitignore").write_text("*\n")
    return d


def read(path):
    out = []
    if Path(path).exists():
        for line in Path(path).read_text("utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                pass  # a line cut short by a crash
    return out


HEX = re.compile(r"[0-9a-f]{7,64}")


def tasks(d):
    """tasks.jsonl in d. Ids and commits reach git's command line and file paths, so anything but hex is refused:
    a crafted --output=... would make git write files."""
    out = read(Path(d) / "tasks.jsonl")
    bad = [t.get("id") for t in out if not all(isinstance(t.get(k), str) and HEX.fullmatch(t[k])
                                               for k in ("id", "base", "fix"))]
    if bad:
        raise SystemExit(f"{Path(d) / 'tasks.jsonl'}: tasks with ids or commits that aren't hex: {bad[:5]}")
    return out


def append(path, obj):
    """Add one line. A line a crash cut short is ended first, so this one isn't glued to it and lost too."""
    with open(path, "ab+") as f:
        f.seek(0, 2)
        torn = f.tell() > 0 and (f.seek(-1, 2), f.read(1))[1] != b"\n"
        f.write((b"\n" if torn else b"") + (json.dumps(obj) + "\n").encode("utf-8"))


def latest(results, by_version=False):
    """The last result per run: a retried run replaces the earlier one. With by_version, runs of different
    agent versions are kept apart instead."""
    def key(r):
        return r["task"], r["agent"], r["attempt"], r.get("agent_version") if by_version else None
    return list({key(r): r for r in results}.values())


def slug(name):
    return re.sub(r"[^\w.-]+", "_", name).strip("_") or "x"


def run_dir(root, task_id, agent, version, attempt):
    """Prompt, logs, diff and test output of one run."""
    return state(root) / "runs" / task_id / slug(f"{agent}@{version}" if version else agent) / str(attempt)
