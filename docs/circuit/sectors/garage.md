# Sector: garage

One pool of self-hosted GitHub Actions runners on one machine, shared by every repo that
joins it. Read when work touches `garage/`, `scripts/garage.py` or `docs/garage.md`.

## Rulings

- Its goals, in the owner's order: a runner idle in one repo serves another repo's queued job;
  a new project gets runners without building containers; containers start on demand and stop
  when idle. (#59 decision 1)
- No priority shares: repos take turns, one runner each per round; within a repo the label set
  whose oldest job has waited longest goes first, and GitHub picks the job. (#59 decision 2,
  docs/garage.md)
- No GitHub organization needed: one just-in-time runner is registered per job, for that job's
  repo, which works on personal accounts. (#59 decision 3)
- Off until started, with nothing machine-specific in the code; Linux (systemd user unit) and
  macOS (launchd agent). (#59 decision 4)
- Not goals: webhooks (the garage polls, because a home machine has no public endpoint),
  GitHub Enterprise Server, Windows, and re-running failed jobs, which a person decides on
  GitHub. (#59)
- The recipe (`start`, `stop`, `exec`, `cleanup` and the optional `limits`) is the only part
  that knows about Docker or LXD; each runner has its own network and its own Docker.
  (#59 decision 6, #93)
- Runner limits live in the machine config: `limits` holds the normal CPU and memory and the
  boosted ones. `boost` acts at once, and refuses without normal limits or without boost
  values; `unboost` restores the normal ones. (#93)
- Only the service applies limits, through the recipe's `limits` command: after every runner
  start, and when the config changes. A change that lowers a limit waits on a busy runner
  until its job ends; a raise is applied live. (#93)
- The LXD recipe checks a new runner's network before installing into it and, on failure,
  prints the host firewall commands; pitcall never changes the host's firewall. (#64)
- A joined repo is trusted like the operator's own code: its jobs share runners and caches with
  every other joined repo's. Public repos are refused without `--allow-public`, which still
  prints the fork pull request risk. (#59 decision 7, docs/garage.md)
- The credential is a dedicated fine-grained token in an owner-only file; it goes only to
  `api.github.com`, in a header. The machine config holds no secrets. (#59 decision 8)
- pitcall's CI never touches real runners or writes to GitHub; a manual acceptance check
  covers the rest. (#59 decision 9)
- Standard library only, because an unattended service must not depend on an installed
  package. (#59 decision 10)
- The installed copy lives in XDG data, never in the plugin directory, and imports nothing from
  the plugin, because a plugin update can delete the old version's directory.
  (#59 decision 11; tests/test_garage_self_contained.py)
- `join` changes nothing without `--yes`, because Claude runs commands non-interactively.
  (#59 decision 12)
- `garage init` writes the machine config only when given both `--runners` and `--recipe`: the
  recipe is a security choice pitcall does not make. It never takes the token; it prints how
  to create the token file. (#63)
- `/pitcall:setup` offers `garage init` once on a machine with no garage config and runs it
  only on the human's yes, with the values they name. (#63)
- `/pitcall:garage` wraps `garage init`, `join`, `leave` (as `exit`), `boost`, `unboost` and
  `status` and adds no behaviour of its own: `join` is always run dry first, and the session
  never adds `--allow-public`, `--force` or a value the human did not give. `start` and
  `stop` stay typed by hand. (#94)
- Registration names carry a random 8-hex garage id, not the hostname, so a second machine's
  reconcile never deletes this one's runners and the hostname is not leaked. (#59 decision 13)
- A job is served only when its `runs-on` label set equals a confirmed set, case-insensitive
  and order ignored; jobs asking for GitHub-hosted labels never match, so joining needs no
  workflow edits. (#59 decision 14)
- The JIT config travels only in `ACTIONS_RUNNER_INPUT_JITCONFIG`, never on a command line or
  in a log. (#59 decision 15)
- A repo's `runner` section (`env`, `setup`) is read from its default branch only, so a pull
  request cannot change a command that runs as root in a shared runner. (#59 decision 16)
- `env` names the host side reads make the repo config invalid, and the `runner` section has
  size limits that keep every variable under the OS limits. (#59 amendments 1 and 2)
- The service refuses to run as root; root happens only inside a runner. (#59)
- No job starts in a runner whose cleanup failed. After a crash or reboot the service
  reconciles before polling: cleanup first, then registrations are deleted. (#59)
- `garage start` prints the `loginctl enable-linger` command but does not run it. (#59)
- The stop timeout is 5 minutes, because the service managers' defaults would leave jobs
  running. (#59)
- GitHub's status-filtered run lists can miss a queued run for good, so each poll also reads
  the newest page of the unfiltered list and takes the union by run id. (#65)
- `cleanup` keeps caches between jobs, including the tool cache (`_tool`), so a job from one
  repo can read or tamper with what another repo cached. (#69)
- A config change the service cannot read is not applied; it carries on with the last one it
  read and `garage status` shows the error. (docs/garage.md)

## How it is built

- `scripts/garage.py` is the front end (`init|start|stop|status|join|leave|boost|unboost`);
  everything the service runs is under `garage/`, which `garage start` copies out. Docker and LXD
  example recipes ship in `garage/recipes/`.
- Machine config `~/.config/pitcall/garage.json`, installed code
  `~/.local/share/pitcall/garage/`, state `~/.local/state/pitcall/garage.json`, each honouring
  its `XDG_*` variable as the service manager sees it. (docs/garage.md)
