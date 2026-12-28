"""Pull published files only. Never merge the other site's branch or run its code."""
import base64
import json
import os
from pathlib import Path
import re
import subprocess

PRIMARY = "QiuzhenCourse"
CHANNEL = "QiuzhenPython"
DATA = "python4data-26fall"
MIDDLE = "middle101-26fall"
STATE = ".github/publication-versions.json"
SHA = re.compile("[0-9a-f]{40}")


def allowed(course, path):
    if course == DATA:
        return bool(re.fullmatch(r"source/lecture-[0-9]{2}(?:-part-[0-9]+)?\.ipynb", path))
    if course == MIDDLE:
        return path == "assets/lecture.css" or (".." not in path and bool(re.fullmatch(
            r"source/(?:coursework/)?[\w-][\w. -]{0,120}\.(?:ipynb|py|md|txt|csv)", path)))
    return False


def run(*args, data=None):
    return subprocess.check_output(args, input=data)


def local_files(course):
    result = {}
    for item in run("git", "ls-tree", "-rz", "HEAD", "--", "source", "assets/lecture.css").split(b"\0"):
        if not item:
            continue
        header, path = item.decode().split("\t", 1)
        mode, kind, sha = header.split()
        if allowed(course, path):
            if (mode, kind) != ("100644", "blob"):
                raise ValueError(f"Not a regular source file: {path}")
            result[path] = sha
    return result


def snapshot(repo, course):
    def get(endpoint):
        return json.loads(run("gh", "api", f"repos/{repo}/git/{endpoint}"))

    def blob(sha, limit):
        if not SHA.fullmatch(sha):
            raise ValueError("Invalid blob ID")
        response = get("blobs/" + sha)
        data = base64.b64decode(response["content"])
        if len(data) > limit or run("git", "hash-object", "--stdin", data=data).decode().strip() != sha:
            raise ValueError(f"Invalid or oversized publication {sha}")
        return data

    tree = get("trees/main?recursive=1")
    if tree["truncated"]:
        raise ValueError("Incomplete publication tree")
    files, versions = {}, {}
    for entry in tree["tree"]:
        path = entry["path"]
        if path != STATE and not allowed(course, path):
            continue
        if entry["mode"] != "100644" or entry["type"] != "blob":
            raise ValueError(f"Not a regular publication: {path}")
        if path == STATE:
            versions = json.loads(blob(entry["sha"], 1024 * 1024))
        else:
            files[path] = entry["sha"]
    return files, versions, blob


def plan(owner, course, here, there, local, remote):
    # A receipt [generation, blob] records a file known equal at both ends.
    # Only the receiver needs to record it. The sender can read it on the next
    # run, including when the receiver edited again before the sender polled.
    updates, receipts, conflicts = {}, dict(local), []
    for path in sorted(here.keys() | there.keys() | local.keys()):
        if not allowed(course, path):
            continue
        ours, theirs = here.get(path), there.get(path)
        left, right = local.get(path), remote.get(path)
        for record in (left, right):
            if record is not None:
                n, digest = record
                if type(n) is not int or n < 1 or not SHA.fullmatch(digest):
                    raise ValueError(f"Invalid publication receipt: {path}")
        if left and right and left[0] == right[0] and left != right:
            conflicts.append(path)
            continue
        generation, base = max(left or [0, ""], right or [0, ""])
        if not ours and not theirs:
            continue
        if ours == theirs:
            if ours == base and not local:
                receipts[path] = right
            elif ours != base:
                receipts[path] = [generation + 1, ours]
            continue
        if not generation:
            # Only the Middle101 teacher service supports creating new source files.
            if course != MIDDLE or path == "assets/lecture.css" or (ours and theirs):
                conflicts.append(path)
                continue
            if owner != PRIMARY or ours:
                continue
        elif not ours or not theirs:
            conflicts.append(path)  # Never propagate a deletion or resurrect a removed file.
            continue
        elif theirs == base:
            continue  # Local change waiting for the other site to pull.
        elif ours != base:
            conflicts.append(path)
            continue
        updates[path] = theirs
        receipts[path] = [generation + 1, theirs]
    if conflicts:
        raise ValueError("Reconcile both copies before publishing: " + ", ".join(conflicts))
    return updates, receipts


def main():
    owner, course = os.environ["GITHUB_REPOSITORY"].split("/")
    peer = {PRIMARY: CHANNEL, CHANNEL: PRIMARY}[owner]
    if course not in (DATA, MIDDLE) or os.environ["GITHUB_REF"] != "refs/heads/main":
        raise ValueError("Only the course main branches may publish")
    if run("git", "status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Expected a clean checkout")
    state = Path(STATE)
    local = json.loads(state.read_bytes()) if state.exists() else {}
    here = local_files(course)
    there, remote, blob = snapshot(f"{peer}/{course}", course)
    updates, receipts = plan(owner, course, here, there, local, remote)
    for path, sha in updates.items():
        data = blob(sha, (10 if course == DATA else 5) * 1024 * 1024)
        if path.endswith(".ipynb"):
            nb = json.loads(data)
            if nb.get("nbformat") != 4 or not isinstance(nb.get("cells"), list) or not nb["cells"]:
                raise ValueError(f"Invalid notebook: {path}")
        # Stage exact bytes without materializing or executing peer files here.
        run("git", "hash-object", "-w", "--stdin", data=data)
        run("git", "update-index", "--add", "--cacheinfo", "100644", sha, path)
        print(f"Received {path} ({sha[:12]}) from {peer}")
    if receipts != local:
        state.write_text(json.dumps(receipts, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                         encoding="utf-8")
        run("git", "add", "--", STATE)
    print(f"Compared {len(here)} files with {peer}/{course}. Updated {len(updates)}.")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        print("changed=" + ("true" if updates else "false"), file=out)


if __name__ == "__main__":
    main()
