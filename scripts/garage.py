#!/usr/bin/env python3
"""The garage's CLI: `init`, `start`, `stop`, `status`, `join`, `leave`, `boost`, `unboost`.

The garage itself -- the service, its scheduling, its recipes -- lives in this plugin's
`garage/` directory. `start` copies that directory to `$XDG_DATA_HOME/pitcall/garage/` and
points the service there (decision 11): a plugin update can remove the versioned directory
it came from, and a service pointing into it would crash-loop. This file is the one garage
file that imports from `scripts/` (`tracker.origin_repo`, for `join` and `leave` run in a
checkout); nothing under `garage/` imports anything outside it.

Every subcommand except `status` and `init` refuses without the machine config and says where to
copy it from. Service-manager commands go through an injected `run`, so tests never call
`systemctl`, `launchctl` or `loginctl`.
"""

from __future__ import annotations

import argparse
import json
import os
import pwd
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent
GARAGE = PLUGIN / "garage"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(GARAGE))
import tracker  # noqa: E402
import garage_config  # noqa: E402
import garage_github  # noqa: E402
import garage_join  # noqa: E402
import garage_paths  # noqa: E402
import garage_state  # noqa: E402
import garage_units  # noqa: E402

PLATFORMS = ("linux", "darwin")


@dataclass
class Ctx:
    env: dict
    run: Callable
    platform: str
    uid: int


def plugin_version():
    return json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())["version"]


def fail(message):
    print(f"garage: {message}", file=sys.stderr)
    return 1


def unsupported(ctx):
    return fail(f"unsupported platform {ctx.platform!r}: the garage runs on Linux (systemd) "
                f"and macOS (launchd).")


def call(ctx, argv):
    """One service-manager command; 127 when the program is not installed."""
    try:
        return ctx.run(argv, capture_output=True, text=True)
    except FileNotFoundError:
        return subprocess.CompletedProcess(argv, 127, "", f"{argv[0]}: not found")


def call_all(ctx, commands):
    for argv in commands:
        result = call(ctx, argv)
        if result.returncode != 0:
            why = (result.stderr or result.stdout).strip() or f"exit {result.returncode}"
            return fail(f"{' '.join(argv)} failed: {why}")
    return 0


def unit_path(ctx):
    if ctx.platform == "linux":
        return garage_units.systemd_unit_path(ctx.env)
    return garage_units.launchd_plist_path(ctx.env)


def service_running(ctx):
    return call(ctx, garage_units.status_command(ctx.platform, ctx.uid)).returncode == 0


def busy_jobs(ctx):
    """`  r1: owner/name job` for each runner the state file says is busy."""
    state = garage_state.read_state(garage_paths.state_file_path(ctx.env)) or {}
    runners = state.get("runners")  # a hand-edited or foreign file can hold anything here
    runners = runners if isinstance(runners, dict) else {}
    return [f"  {name}: {runner.get('repo')} {runner.get('job') or '(job not yet named)'}"
            for name, runner in sorted(runners.items())
            if isinstance(runner, dict) and runner.get("state") == "busy"]


def install(ctx):
    """Put this plugin's `garage/` in the install directory; returns (target, previous).

    The copy is staged beside the installed one and swapped in by renames, so a failure leaves the
    installed code as it was. `previous` keeps the code it replaced until the start succeeds.
    """
    target = garage_paths.install_dir(ctx.env)
    fresh, previous = (target.with_name(target.name + suffix) for suffix in (".new", ".old"))
    for leftover in (fresh, previous):
        shutil.rmtree(leftover, ignore_errors=True)
    try:
        shutil.copytree(GARAGE, fresh, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (fresh / "VERSION").write_text(plugin_version() + "\n")
        if target.exists():
            target.rename(previous)
        fresh.rename(target)
    except OSError:
        shutil.rmtree(fresh, ignore_errors=True)
        put_back(target, previous)
        raise
    return target, previous


def put_back(target, previous):
    """Return the code a failed start replaced; a first install has none to return."""
    if previous.exists():
        shutil.rmtree(target, ignore_errors=True)
        previous.rename(target)


def write_unit(ctx, target):
    entry = target / "garage_service.py"
    path = unit_path(ctx)
    search = ctx.env.get("PATH")  # the recipes find docker or lxc where this shell does
    path.parent.mkdir(parents=True, exist_ok=True)
    if ctx.platform == "linux":
        path.write_text(garage_units.systemd_unit(sys.executable, entry, search))
        return
    log = garage_paths.state_home(ctx.env) / "pitcall" / "garage.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(garage_units.launchd_plist(sys.executable, entry, log, search))


def warn_linger(ctx):
    user = ctx.env.get("USER") or pwd.getpwuid(ctx.uid).pw_name
    result = call(ctx, ["loginctl", "show-user", user, "-p", "Linger"])
    if result.returncode == 0 and garage_units.linger_enabled(result.stdout):
        return
    print(f"garage: lingering is off for {user}, so the service stops when you log out. "
          f"To keep it running: loginctl enable-linger {user}")


def cmd_start(ctx, cfg, config_path):
    if ctx.platform not in PLATFORMS:
        return unsupported(ctx)
    try:
        garage_github.check_token_file(garage_paths.expand(cfg["token_file"], ctx.env))
    except garage_github.TokenFileError as exc:
        return fail(str(exc))
    garage_id = garage_config.ensure_id(config_path)
    running = service_running(ctx)
    try:
        target, previous = install(ctx)
    except OSError as exc:
        return fail(f"cannot install the garage's code: {exc}; the installed code is unchanged.")
    try:
        write_unit(ctx, target)
    except OSError as exc:
        put_back(target, previous)
        return fail(f"cannot write {unit_path(ctx)}: {exc}")
    if running:
        jobs = busy_jobs(ctx)
        print("garage: restarting the running service to pick up the refreshed code"
              + ("; that ends these jobs, which fail on GitHub:" if jobs else "."))
        for line in jobs:
            print(line)
    if call_all(ctx, garage_units.start_commands(ctx.platform, ctx.uid, running, ctx.env)):
        put_back(target, previous)
        return 1
    shutil.rmtree(previous, ignore_errors=True)
    if ctx.platform == "linux":
        warn_linger(ctx)
    print(f"garage: started -- id {garage_id}, {cfg['runners']} runners, code in {target}.")
    return 0


def cmd_stop(ctx):
    if ctx.platform not in PLATFORMS:
        return unsupported(ctx)
    if not unit_path(ctx).exists():
        print("garage: not installed, so there is nothing to stop.")
        return 0
    running = service_running(ctx)
    jobs = busy_jobs(ctx) if running else []  # a stopped service's state file is history
    if jobs:
        print("garage: stopping; these jobs end now and fail on GitHub:")
        for line in jobs:
            print(line)
    if call_all(ctx, garage_units.stop_commands(ctx.platform, ctx.uid, running)):
        return 1
    if not running:
        print("garage: already stopped; the service is disabled, so it stays stopped.")
        return 0
    print("garage: stopped. On its way down the service deleted unclaimed registrations "
          "and cleaned and stopped every runner, keeping their disks.")
    return 0


def service_line(ctx):
    if ctx.platform not in PLATFORMS:
        return f"unsupported platform {ctx.platform!r}"
    if not unit_path(ctx).exists():
        return "not installed (run garage start)"
    state = "running" if service_running(ctx) else "stopped"
    version_file = garage_paths.install_dir(ctx.env) / "VERSION"
    have = version_file.read_text().strip() if version_file.exists() else "none"
    want = plugin_version()
    code = (f"code {want} matches this plugin" if have == want
            else f"installed {have}, plugin {want}: run garage start")
    return f"{state}; {code}"


def token_line(ctx, cfg):
    if cfg is None:
        return "unknown (no machine config)"
    path = garage_paths.expand(cfg["token_file"], ctx.env)
    try:
        garage_github.check_token_file(path)
    except garage_github.TokenFileError as exc:
        return str(exc)
    return f"{path} (readable by its owner only)"


APPLIES = {
    "stopped": "The service is not running: it applies at garage start.",
    "old": "The running service cannot apply limits yet: run garage start (it restarts the "
           "service, which ends running jobs).",
}


def service_can_apply(ctx):
    """'stopped', 'old' (a service that cannot apply limits) or 'ok'."""
    if ctx.platform not in PLATFORMS or not service_running(ctx):
        return "stopped"
    state = garage_state.read_state(garage_paths.state_file_path(ctx.env)) or {}
    return "ok" if state.get("limits_command") is True else "old"


def pair(values):
    return f"{values['cpu']} CPU, {values['memory']}"


def cmd_boost(ctx, args, cfg, config_path):
    if args.cpu is not None and not (args.cpu.isascii() and args.cpu.isdecimal()
                                     and len(args.cpu) <= 9 and int(args.cpu) >= 1):
        return fail("boost: --cpu must be a whole number of at least 1")
    if args.memory is not None and not garage_config.valid_memory(args.memory):
        return fail("boost: --memory must be like 12GiB or 512MiB")
    if "limits" not in cfg["recipe"]:
        return fail("this garage's recipe has no `limits` command, so boost is not supported. "
                    "Add recipe.limits (docs/garage.md, Runner limits) and run garage start.")
    if "limits" not in cfg:
        return fail(f"boost needs normal limits to go back to: set limits.cpu and limits.memory "
                    f"in {config_path}.")
    values = dict(cfg["limits"].get("boost", {}))
    if args.cpu is not None:
        values["cpu"] = int(args.cpu)
    if args.memory is not None:
        values["memory"] = args.memory
    missing = [key for key in ("cpu", "memory") if key not in values]
    if missing:
        return fail(f"no boost value for {' and '.join(missing)}: set limits.boost in "
                    f"{config_path}, or pass {' and '.join('--' + k for k in missing)}.")
    boosted = {"cpu": values["cpu"], "memory": values["memory"]}
    try:
        garage_config.update_machine_config(config_path,
                                            lambda raw: raw.__setitem__("boosted", boosted))
    except (garage_config.ConfigError, OSError, ValueError) as exc:
        return fail(str(exc))
    situation = service_can_apply(ctx)
    print(f"garage: boosted to {pair(boosted)} (normal: {pair(cfg['limits'])}).")
    print("  " + APPLIES.get(situation,
                             "The service applies it at its next poll, without interrupting jobs."))
    print("  garage status shows the limits in force; garage unboost puts the normal ones back.")
    return 0


def cmd_unboost(ctx, cfg, config_path):
    if "boosted" not in cfg:
        print("garage: not boosted; nothing changed.")
        return 0
    try:
        garage_config.update_machine_config(config_path, lambda raw: raw.pop("boosted", None))
    except (garage_config.ConfigError, OSError, ValueError) as exc:
        return fail(str(exc))
    if "limits" not in cfg:
        print("garage: not boosted any more. No limits are in force: existing containers keep "
              "the limits they have.")
        return 0
    end = APPLIES.get(service_can_apply(ctx), "Free runners get them at the service's next "
                      "poll; a busy runner keeps its limits until its job ends.")
    print(f"garage: back to the normal limits ({pair(cfg['limits'])}). {end}")
    return 0


def limits_line(ctx, cfg, state):
    """The status line for the limits in force, or None when the config has none."""
    force = garage_config.limits_in_force(cfg) if cfg else None
    if force is None:
        return None
    text = pair(force)
    if force["boosted"]:
        text += f" (boosted; normal {pair(cfg['limits'])})" if "limits" in cfg else " (boosted)"
    if ctx.platform not in PLATFORMS or not service_running(ctx):
        return f"limits: {text} — applied when the service starts"
    if not state or state.get("limits_command") is not True:
        return (f"limits: {text} — not applied: the running service was started before limits "
                "existed or without recipe.limits; run garage start")
    if state.get("limits") != force:
        return f"limits: {text} — the service has not read this yet"
    return f"limits: {text}"


def cmd_status(ctx):
    cfg = None
    try:
        cfg = garage_config.load_machine_config(garage_paths.machine_config_path(ctx.env))
    except garage_config.ConfigError as exc:
        print(f"config: {exc}")
    state = garage_state.read_state(garage_paths.state_file_path(ctx.env))
    print(garage_state.render_status(service_line(ctx), token_line(ctx, cfg), state, time.time(),
                                     limits=limits_line(ctx, cfg, state)),
          end="")  # render_status ends its last line itself
    return 0


def resolve_repo(args):
    if args.repo:
        return args.repo
    try:
        return tracker.origin_repo()
    except FileNotFoundError:  # no gh on this machine
        raise tracker.TrackerError("gh: not found") from None


INIT_NEEDS = """init needs both --runners and --recipe; nothing was written.
  --runners N       how many runners (r1 … rN); each runs one job at a time
  --recipe docker   each runner is a privileged Docker container: a job in it can become root on this machine
  --recipe lxd      each runner is an unprivileged LXD container; your user must be in the lxd group, which is root-equivalent"""

TOKEN_STEPS = """Next, the token. Create a fine-grained personal access token used for nothing else:
  Repository access:       each repo you will join
  Repository permissions:  Administration read and write, Actions read, Contents read
Put it in a file only you can read. Paste the token, press Enter, then Ctrl-D:
  mkdir -p {dir}
  (umask 077; cat > {file})
  chmod 600 {file}"""


def write_new_config(path, text):
    """Write the whole file through a temp file and a rename, so a failure leaves no half file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".garage-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def cmd_init(ctx, args):
    if ctx.platform not in PLATFORMS:
        return unsupported(ctx)
    if args.runners is None or args.recipe is None:
        return fail(INIT_NEEDS)
    if not (args.runners.isdecimal() and int(args.runners) >= 1):
        return fail("runners: must be a whole number of at least 1")
    path = garage_paths.machine_config_path(ctx.env)
    if (path.exists() or path.is_symlink()) and not args.force:
        return fail(f"a garage config already exists at {path}. --force replaces it, "
                    f"and its joined repos and its id are lost.")
    example = garage_config.EXAMPLE_PATH
    try:
        raw = json.loads(example.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return fail(f"cannot read the example config {example}: {exc}")
    recipes = garage_paths.install_dir(ctx.env) / "recipes" / args.recipe
    token = garage_paths.config_home(ctx.env) / "pitcall" / "garage.token"
    raw["runners"] = int(args.runners)
    # Every command the example names, the optional `limits` among them.
    raw["recipe"] = {name: str(recipes / f"{name}.sh") for name in raw["recipe"]}
    raw["token_file"] = str(token)
    text = json.dumps(raw, indent=2) + "\n"
    try:
        garage_config.parse_machine_config(text)
        write_new_config(path.resolve(), text)  # a symlinked config is written through
    except garage_config.ConfigError as exc:
        return fail(str(exc))
    except OSError as exc:
        return fail(f"cannot write {path}: {exc.strerror or exc}")
    print(f"garage: wrote {path} ({raw['runners']} runners, {args.recipe} recipe).")
    if not token.exists():
        print(TOKEN_STEPS.format(dir=token.parent, file=token))
    else:
        try:
            garage_github.check_token_file(token)
            print(f"token file {token}: present, and only you can read it.")
        except garage_github.TokenFileError as exc:
            print(f"garage: warning: {exc}", file=sys.stderr)
    print("Then: garage.py start to install and start the service, "
          "and garage.py join in each repo's checkout.")
    return 0


def cmd_join(ctx, args, cfg, config_path):
    try:
        token = garage_github.read_token(garage_paths.expand(cfg["token_file"], ctx.env))
    except garage_github.TokenFileError as exc:
        return fail(str(exc))
    try:
        repo = resolve_repo(args)
    except tracker.TrackerError as exc:
        return fail(f"cannot tell which repo this checkout is ({exc}); pass --repo owner/name.")
    return garage_join.run_join(garage_github.GitHub(token), repo, config_path,
                                args.labels, args.allow_public, args.yes)


def cmd_leave(args, config_path):
    try:
        repo = resolve_repo(args)
    except tracker.TrackerError as exc:
        return fail(f"cannot tell which repo this checkout is ({exc}); pass --repo owner/name.")
    return garage_join.run_leave(repo, config_path)


def main(argv=None, env=None, run=subprocess.run, platform=sys.platform, uid=None):
    ap = argparse.ArgumentParser(
        prog="garage", description="One pool of self-hosted runners serving every joined repo.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_init = sub.add_parser("init", help="write the machine config and print the token steps")
    p_init.add_argument("--runners", metavar="N", help="how many runners (r1 … rN)")
    p_init.add_argument("--recipe", choices=("docker", "lxd"), help="how runners are built")
    p_init.add_argument("--force", action="store_true", help="replace an existing config")
    sub.add_parser("start", help="install the service's code, then enable and start it")
    sub.add_parser("stop", help="end running jobs, clean and stop every runner, "
                                "disable the service")
    sub.add_parser("status", help="the service, the token, each runner and each repo")
    p_join = sub.add_parser("join", help="show what joining a repo means; --yes writes it")
    p_join.add_argument("--repo", help="owner/name (default: this checkout's GitHub repo)")
    p_join.add_argument("--labels", help="label sets replacing the found ones: "
                                         '"self-hosted,linux;self-hosted,large"')
    p_join.add_argument("--allow-public", action="store_true",
                        help="join a public repo despite the fork pull request risk")
    p_join.add_argument("--yes", action="store_true", help="write the repo into the machine config")
    p_leave = sub.add_parser("leave", help="remove a repo from the machine config")
    p_leave.add_argument("--repo", help="owner/name (default: this checkout's GitHub repo)")
    p_boost = sub.add_parser("boost", help="raise every runner's CPU and memory limits")
    p_boost.add_argument("--cpu", metavar="N", help="CPUs for this boost (default: limits.boost)")
    p_boost.add_argument("--memory", metavar="SIZE",
                         help="memory for this boost, like 12GiB (default: limits.boost)")
    sub.add_parser("unboost", help="put the normal limits back")
    args = ap.parse_args(argv)

    ctx = Ctx(os.environ if env is None else env, run, platform,
              os.getuid() if uid is None else uid)
    if args.cmd == "status":
        return cmd_status(ctx)
    if args.cmd == "init":
        return cmd_init(ctx, args)
    config_path = garage_paths.machine_config_path(ctx.env)
    try:
        cfg = garage_config.load_machine_config(config_path)
    except garage_config.ConfigError as exc:
        return fail(str(exc))
    if args.cmd == "start":
        return cmd_start(ctx, cfg, config_path)
    if args.cmd == "stop":
        return cmd_stop(ctx)
    if args.cmd == "join":
        return cmd_join(ctx, args, cfg, config_path)
    if args.cmd == "boost":
        return cmd_boost(ctx, args, cfg, config_path)
    if args.cmd == "unboost":
        return cmd_unboost(ctx, cfg, config_path)
    return cmd_leave(args, config_path)


if __name__ == "__main__":
    sys.exit(main())
