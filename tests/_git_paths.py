"""Git's path lists, read NUL-separated (#34).

Split on newlines, a path git quotes (`core.quotePath`: non-ASCII, a quote, a
backslash, a control character) arrives as `"caf\\303\\251.md"`, and one holding
a newline arrives as two entries. `-z` gives every path verbatim.
"""

import os
import subprocess


def git_paths(root, *args):
    """The paths `git <args[0]> -z <args[1:]>` prints in `root`, in git's order.

    Names are decoded with `os.fsdecode`, so one that is not UTF-8 goes back to
    git byte for byte when a gate reads its blob. A failed command raises: a
    failed listing must never read as an empty one.
    """
    cmd = ["git", "-C", str(root), args[0], "-z", *args[1:]]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        raise AssertionError(
            f"{' '.join(cmd)} failed: "
            f"{result.stderr.decode('utf-8', 'replace').strip()}"
        )
    return [os.fsdecode(p) for p in result.stdout.split(b"\0") if p]
