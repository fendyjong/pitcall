#!/usr/bin/env bash
# The parallel-hazard gate as a pull request runs it. The fetch is the point: a
# pull-request checkout holds one merge commit and no base branch, and the checker
# must never be reached with nothing to compare against.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
checker="$here/../../../scripts/parallel_hazards.py"
base="${HAZARDS_BASE:-}"

if [ -z "$base" ]; then
  echo "parallel-hazards: no base branch. Run this step on pull_request events, or pass the 'base' input." >&2
  exit 2
fi
if [ ! -f "$checker" ]; then
  echo "parallel-hazards: $checker is missing. The action needs the whole pitcall repository beside it." >&2
  exit 2
fi

cd "${HAZARDS_PATH:-.}"

# A shallow checkout cuts the merge commit off from the base, so there is no merge
# base and no verdict. Complete it; git refuses --unshallow on a complete clone.
# Submodules are left alone: the checker fetches what it needs in them itself.
deepen=""
if [ "$(git rev-parse --is-shallow-repository)" = "true" ]; then
  deepen="--unshallow"
fi
# shellcheck disable=SC2086
if ! git fetch --no-tags --no-recurse-submodules $deepen origin "+refs/heads/$base:refs/remotes/origin/$base"; then
  echo "NO VERDICT: could not fetch '$base' from origin, so nothing can be compared." >&2
  exit 3
fi

if [ "$(git rev-parse HEAD)" = "$(git rev-parse "origin/$base")" ]; then
  echo "NO VERDICT: HEAD is '$base' itself, so there is no change to check. Check out the pull request, not its base." >&2
  exit 3
fi

exec python3 "$checker" --base "origin/$base"
