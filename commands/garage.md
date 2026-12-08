---
description: Drive this machine's garage with one verb — init, join, exit, boost, unboost or status
argument-hint: <init|join|exit|boost|unboost|status> [options]
---

Run one garage command for your human partner. This command adds nothing to
`${CLAUDE_PLUGIN_ROOT}/scripts/garage.py`: it runs it and relays what it prints, whole.
`${CLAUDE_PLUGIN_ROOT}/docs/garage.md` describes the garage.

## Arguments

`$ARGUMENTS`

The first word is the verb; the rest are its options, passed on unchanged. Run a verb only
because your human partner typed this command or asked for that verb. Never add an option or
a value they did not give.

| Verb | Runs |
|---|---|
| **init** | `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/garage.py init --runners <N> --recipe <docker\|lxd>` |
| **join** | `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/garage.py join`, twice: see below |
| **exit**, or **leave** | `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/garage.py leave` |
| **boost** | `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/garage.py boost` |
| **unboost** | `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/garage.py unboost` |
| **status** | `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/garage.py status` |

**No verb, or any other word** → show this table and run nothing. For `start` or `stop`, say
that they are typed by hand, because they restart or stop the service under running jobs, and
give the command: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/garage.py start` (or `stop`).

## init

Both `--runners` and `--recipe` are needed. If one is missing, run
`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/garage.py init` with no flags, relay the trust line it
prints for each recipe, and ask for the missing value. Never choose the count or the recipe
yourself. Pass `--force` only when it is in the arguments. Never ask for, read or write the
token: relay the token steps `garage init` prints.

## join

1. Run it **without `--yes`**, with the other options as given. It writes nothing. Relay its
   output whole: the repo's visibility, whether the token covers it, the label sets it found
   and the trust line.
2. If it exited 0, ask: "Join `<owner/name>` with these label sets?" Run it again with the
   same options plus `--yes` only on an explicit yes. A `--yes` in the arguments does not skip
   step 1 or the question.
3. If it refused, relay the refusal and stop. Do not retry with other options.

`--allow-public` is passed only when it is in the arguments together with `--repo <owner/name>`.
If it is there without `--repo`, ask which repo and stop. Never add it yourself after a
public repo was refused.

## exit, boost, unboost, status

Run the command with the options as given and relay what it prints. `boost` and `unboost`
print when the change takes effect: at the service's next poll, at `garage start`, or
not until the running service is restarted. Relay that line as it is.
