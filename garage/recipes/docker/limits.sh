#!/bin/sh
# Docker recipe, limits: set the container's CPU and memory limits, running or stopped, without a
# restart. --memory-swap -1: without a swap value Docker refuses to change the memory limit, and
# -1 leaves swap unlimited, so the limit caps RAM only.
set -eu
: "${PITCALL_RUNNER:?PITCALL_RUNNER is not set}"
: "${PITCALL_CPU:?PITCALL_CPU is not set}"
: "${PITCALL_MEMORY:?PITCALL_MEMORY is not set}"

docker update --cpus "$PITCALL_CPU" --memory "$PITCALL_MEMORY" --memory-swap -1 \
  "pitcall-garage-$PITCALL_RUNNER" >/dev/null
