"""Workspaces: a project's editor, dev server and browser tabs together."""
import json, os, re, signal, socket, subprocess, sys, time
from pathlib import Path

from .core import HOME, RUN_DIR, SERVER_WAIT, EDITORS, WORKSPACES, apps, files, load, rank, save, score
from .picker import picker


def read(path):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return ""


def is_project(d):
    return any(os.path.exists(os.path.join(d, f)) for f in
               ("package.json", "Makefile", "manage.py", "pyproject.toml", "Cargo.toml", "go.mod", ".git"))


def detect(d):
    """Work out the editor, server command and tabs for a project folder."""
    d = Path(d)
    run = None
    try:
        scripts = json.loads(read(d / "package.json") or "{}").get("scripts", {})
    except ValueError:
        scripts = {}
    script = next((s for s in ("dev", "start", "serve") if s in scripts), None)
    targets = re.findall(r"^([\w-]+)\s*:(?!=)", read(d / "Makefile"), re.M)
    target = next((t for t in ("dev", "serve", "run", "start") if t in targets), None)
    if script:
        pm = ("pnpm" if (d / "pnpm-lock.yaml").exists() else "yarn" if (d / "yarn.lock").exists()
              else "bun" if (d / "bun.lock").exists() or (d / "bun.lockb").exists() else "npm")
        run = f"{pm} run {script}"
    elif target:
        run = f"make {target}"
    elif (d / "manage.py").exists():
        run = "python3 manage.py runserver"
    tabs = []
    # keep only host and path, so a token saved in the remote never ends up in a tab
    m = re.search(r"url\s*=\s*(?:https?://(?:[^@/\s]*@)?|(?:ssh://)?git@)((?:github|gitlab)\.com)[:/](\S+?)(?:\.git)?\s*$",
                  read(d / ".git" / "config"), re.M)
    if m:
        tabs.append(f"https://{m[1]}/{m[2]}")
    names = {n for _, n, _ in apps()}
    return {"dir": str(d), "editor": next((e for e in EDITORS if e in names), None),
            "run": run, "tabs": tabs}


def started_at(pid):
    return subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)],
                          capture_output=True, text=True).stdout.strip()


def running(name):
    """The server's saved state if it is still alive. The start time guards against reused pids."""
    f = RUN_DIR / f"{name}.json"
    st = load(f, None)
    if st and st["started"] and started_at(st["pid"]) == st["started"]:
        return st
    if st:
        f.unlink()
    return None


def answers(url):
    m = re.match(r"https?://(\[[^\]]+\]|[^:/]+):(\d+)", url)
    try:
        socket.create_connection((m[1].strip("[]"), int(m[2])), timeout=1).close()
        return True
    except OSError:
        return False


def server_url(log):
    text = re.sub(r"\x1b\[[0-9;]*m", "", read(log))
    for m in re.finditer(r"(https?)://(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1?\]):(\d+)", text):
        host = "localhost" if m[2] in ("0.0.0.0", "[::]") else m[2]
        url = f"{m[1]}://{host}:{m[3]}"
        if answers(url):
            return url
    return None


def start_server(name, ws):
    """Start the dev server in the background; return its URL, or None."""
    st = running(name)
    log = RUN_DIR / f"{name}.log"
    if st:
        print(f"→ server already running (pid {st['pid']})")
        return st.get("url") or server_url(log)
    d = Path(ws["dir"])
    if re.match(r"(npm|pnpm|yarn|bun) ", ws["run"]) and not (d / "node_modules").exists():
        try:
            pkg = json.loads(read(d / "package.json") or "{}")
        except ValueError:
            pkg = {}
        if pkg.get("dependencies") or pkg.get("devDependencies"):
            print(f"o: server not started, packages aren't installed. Run: "
                  f"cd '{d}' && {ws['run'].split()[0]} install", file=sys.stderr)
            return None
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "BROWSER": "none"}  # we open the tab ourselves
    with open(log, "w") as out:
        proc = subprocess.Popen(ws["run"], shell=True, cwd=d, env=env, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
    st = {"pid": proc.pid, "started": started_at(proc.pid), "url": None}
    save(RUN_DIR / f"{name}.json", st)
    print(f"→ {ws['run']} (starting…)", flush=True)
    end = time.time() + SERVER_WAIT
    try:
        while time.time() < end:
            if proc.poll() is not None:
                (RUN_DIR / f"{name}.json").unlink()
                print(f"o: the server stopped right away (exit {proc.returncode}). Its last lines:", file=sys.stderr)
                for line in read(log).strip().splitlines()[-8:]:
                    print("   " + line, file=sys.stderr)
                return None
            st["url"] = server_url(log)
            if st["url"]:
                save(RUN_DIR / f"{name}.json", st)
                return st["url"]
            time.sleep(0.2)
    except KeyboardInterrupt:
        print()
    print(f"o: no local address seen yet; the server is still running. Check: o logs {name}", file=sys.stderr)
    return None


def start(name, ws, do):
    d = ws["dir"]
    if not os.path.isdir(d):
        print(f"o: {d} no longer exists. Forget it with: o ws rm {name}", file=sys.stderr)
        return 1
    if do.dry:
        print(f"would start workspace {name}\n  folder  {d}\n  editor  {ws.get('editor') or '-'}"
              f"\n  server  {ws.get('run') or '-'}\n  tabs    {', '.join(['<server address>'] * bool(ws.get('run')) + ws.get('tabs', [])) or '-'}")
        return 0
    bad = 0
    if ws.get("editor"):
        bad |= do.run(["open", "-a", ws["editor"], d], f"{ws['editor']}: {d.replace(str(HOME), '~', 1)}")
    if ws.get("run"):
        url = start_server(name, ws)
        bad |= do.url(url) if url else 1
    for tab in ws.get("tabs", []):
        bad |= do.url(tab)
    return bad


def stop(name):
    st = running(name)
    if not st:
        print(f"{name} is not running")
        return
    for sig, tries in ((signal.SIGTERM, 25), (signal.SIGKILL, 10)):
        try:
            os.killpg(st["pid"], sig)  # the whole group: npm, node and their children
            for _ in range(tries):
                time.sleep(0.2)
                os.killpg(st["pid"], 0)
        except (ProcessLookupError, PermissionError):  # macOS says EPERM for a group of zombies
            break
    f = RUN_DIR / f"{name}.json"
    if f.exists():
        f.unlink()
    print(f"stopped {name}")


def reserved():
    from .registry import COMMANDS
    return COMMANDS


def find_project(query, usage, tty):
    path = os.path.abspath(os.path.expanduser(query))
    if ("/" in query or query in (".", "..")) and os.path.isdir(path):
        return path
    dirs = [i for i in files() if i[0] == "folder" and is_project(i[2])]
    hits = [h for h in rank(query, dirs, usage) if score(query, h[0][1]) >= 55]
    if not hits:
        sys.exit(f"o: no project folder matches '{query}'. Try: o start /path/to/project")
    top = [h[0] for h in hits if score(query, h[0][1]) == score(query, hits[0][0][1])]
    if len(top) > 1:  # it will run a command, so never guess between projects
        if tty:
            choice = picker(top, usage)
            return choice[2] if choice else sys.exit(0)
        sys.exit("o: several projects match, give the path:\n" + "\n".join("   " + t[2] for t in top))
    return top[0][2]


def workspace_command(cmd, rest, do, usage, tty):
    spaces = load(WORKSPACES, {})
    if cmd == "start":
        if len(rest) != 1:
            sys.exit("o: use it like: o start portfolio")
        name = rest[0].lower()
        if name not in spaces:
            d = find_project(rest[0], usage, tty)
            if "/" in name or name.startswith("."):
                name = re.sub(r"[^\w-]+", "-", os.path.basename(d).lower()).strip("-")
            if not re.fullmatch(r"[\w-]+", name) or name in reserved():
                sys.exit(f"o: '{name}' can't be a workspace name.")
            known = next((n for n, w in spaces.items() if w["dir"] == d), None)
            if known:
                name = known
            else:
                spaces[name] = detect(d)
                if not do.dry:
                    save(WORKSPACES, spaces)
                    print(f"saved workspace: next time just type  o {name}")
        return start(name, spaces[name], do)
    if cmd == "stop":
        names = [r.lower() for r in rest] or [n for n in spaces if running(n)]
        for n in names:
            if n not in spaces:
                sys.exit(f"o: no workspace called '{n}'.")
            if do.dry:
                print(f"would stop {n}")
            else:
                stop(n)
        if not names:
            print("nothing is running")
        return 0
    if cmd == "logs":
        name = rest[0].lower() if rest else next((n for n in spaces if running(n)), None)
        log = RUN_DIR / f"{name}.log"
        if name not in spaces or not log.exists():
            sys.exit("o: no server log for that workspace.")
        try:
            return subprocess.run(["tail", "-n", "40", *(["-f"] if tty else []), str(log)]).returncode
        except KeyboardInterrupt:
            return 0
    # ws
    if not rest:
        if not spaces:
            print("no workspaces yet. Make one with: o start <project>")
        for n, w in sorted(spaces.items()):
            st = running(n)
            print(f"  {'●' if st else '○'} {n:<18} {(st.get('url') or 'running') if st else 'stopped':<24}"
                  f" {w['dir'].replace(str(HOME), '~', 1)}   [{w.get('run') or 'no server'}]")
        return 0
    if rest == ["edit"]:
        if not WORKSPACES.exists():
            sys.exit("o: no workspaces yet. Make one with: o start <project>")
        return do.run(["open", "-t", str(WORKSPACES)], str(WORKSPACES))
    if len(rest) == 2 and rest[0] == "rm":
        name = rest[1].lower()
        if name not in spaces:
            sys.exit(f"o: no workspace called '{name}'.")
        if running(name):
            stop(name)
        del spaces[name]
        save(WORKSPACES, spaces)
        print(f"forgot workspace {name} (its folder is untouched)")
        return 0
    if len(rest) >= 3 and rest[1] in ("add", "run") and rest[0].lower() in spaces:
        ws, value = spaces[rest[0].lower()], " ".join(rest[2:])
        if rest[1] == "run":
            ws["run"] = value
        else:
            if not re.match(r"https?://", value, re.I):
                value = "https://" + value
            if value not in ws.setdefault("tabs", []):
                ws["tabs"].append(value)
        save(WORKSPACES, spaces)
        print(f"saved: {rest[0].lower()} {'server is' if rest[1] == 'run' else 'also opens'} {value}")
        return 0
    sys.exit("o: try: o ws | o ws <name> add <url> | o ws <name> run \"<command>\" | o ws rm <name> | o ws edit")
