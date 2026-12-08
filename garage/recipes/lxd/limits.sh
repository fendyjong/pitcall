#!/bin/sh
# LXD recipe, limits: set the container's CPU and memory limits, running or stopped, without a
# restart.
set -eu
: "${PITCALL_RUNNER:?PITCALL_RUNNER is not set}"
: "${PITCALL_CPU:?PITCALL_CPU is not set}"
: "${PITCALL_MEMORY:?PITCALL_MEMORY is not set}"

lxc config set "pitcall-garage-$PITCALL_RUNNER" \
  limits.cpu="$PITCALL_CPU" limits.memory="$PITCALL_MEMORY"
