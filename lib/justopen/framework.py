"""The shell framework: plugins, themes, updates, setup, your own commands."""
import os, re, shlex, subprocess, sys, time
from pathlib import Path

from .core import CONFIG, HOME, ROOT, load
from .registry import command
from .system import confirm, move_to_trash, short
from .workspaces import running, stop

GROUP = "Customize"
NAME = r"[A-Za-z0-9][\w.-]*"
OMZ_URL = "https://github.com/ohmyzsh/ohmyzsh.git"
BEGIN, END = "# >>> justopen >>>", "# <<< justopen <<<"
BLOCK = r"# >>> (?:justopen|just-o) >>>.*?# <<< (?:justopen|just-o) <<<"  # it was called just-o in 1.0.0
STARTER_PLUGINS = ["git", "jump", "sudo", "man-colors"]


def git(*args, cwd=None, show=False):
    r = subprocess.run(["git", *args], cwd=cwd, text=True, capture_output=not show)
    return r.returncode, "" if show else (r.stdout or r.stderr).strip()


def write(name, text):
    CONFIG.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG / (name + ".tmp")
    tmp.write_text(text)
    tmp.replace(CONFIG / name)


def read(name):
    try:
        return (CONFIG / name).read_text().strip()
    except OSError:
        return ""


def omz_dir():
    """An existing Oh My Zsh, or our own copy of it."""
    for d in (os.environ.get("O_OMZ"), HOME / ".oh-my-zsh", CONFIG / "vendor" / "ohmyzsh"):
        if d and (Path(d) / "oh-my-zsh.sh").exists():
            return Path(d)
    return None


def need_omz():
    d = omz_dir()
    if d:
        return d
    d = CONFIG / "vendor" / "ohmyzsh"
    print("Getting the Oh My Zsh collection (one time)...", flush=True)
    d.parent.mkdir(parents=True, exist_ok=True)
    if git("clone", "--depth=1", "--quiet", OMZ_URL, str(d), show=True)[0]:
        sys.exit("o: could not download it. Are you online?")
    return d


# ---------- plugins ----------
def plugin_file(name):
    if name.startswith("omz/"):
        d, base = omz_dir(), name[4:]
        roots = [d / "custom" / "plugins", d / "plugins"] if d else []
    else:
        base, roots = name, [CONFIG / "plugins", ROOT / "plugins"]
    if not re.fullmatch(NAME, base):
        sys.exit(f"o: '{name}' is not a plugin name")
    for r in roots:
        f = r / base / f"{base}.plugin.zsh"
        if f.exists() or (r / base / f"_{base}").exists():
            return f
    return None


def enabled():
    return read("enabled").split()


def available_plugins():
    mine = [d.name for r in (CONFIG / "plugins", ROOT / "plugins") if r.is_dir() for d in r.iterdir() if d.is_dir()]
    d = omz_dir()
    return sorted(set(mine)), sorted("omz/" + p.name for p in (d / "plugins").iterdir() if p.is_dir()) if d else []


def about(name):
    f = plugin_file(name)
    first = f.read_text(errors="replace").splitlines()[:1] if f and f.exists() else []
    return first[0].lstrip("# ") if first and first[0].startswith("#") else ""


def reload_hint():
    print("Run  o reload  to use it now.")
    return 0


@command("plugin", "list|enable|disable|add|rm", "turn features on and off, or add one from GitHub", GROUP, 0, 99)
def plugin(ctx, args):
    verb, rest = (args or ["list"])[0], args[1:]
    on = enabled()
    if verb == "list":
        mine, omz = available_plugins()
        for n in mine:
            print(f"  {'●' if n in on else '○'} {n:<26} {about(n)}")
        if rest == ["all"]:
            print("\n".join(f"  {'●' if n in on else '○'} {n}" for n in omz))
        else:
            for n in on:
                if n.startswith("omz/"):
                    print(f"  ● {n}")
            print(f"\nAlso: {len(omz) or 'every'} Oh My Zsh plugin{'s' if len(omz) != 1 else ''}, like  o plugin enable omz/docker"
                  + ("   (all: o plugin list all)" if omz else ""))
        return 0
    if not rest:
        sys.exit(f"o: which plugin? o plugin {verb} <name>")
    if verb == "enable":
        for n in rest:
            if n.startswith("omz/"):
                need_omz()
            if not plugin_file(n):
                sys.exit(f"o: no plugin called '{n}'. See: o plugin list")
            if n not in on:
                on.append(n)
        write("enabled", "\n".join(on) + "\n")
        print("enabled " + ", ".join(rest))
        return reload_hint()
    if verb == "disable":
        missing = [n for n in rest if n not in on]
        if missing:
            sys.exit(f"o: not enabled: {', '.join(missing)}")
        write("enabled", "\n".join(n for n in on if n not in rest) + "\n")
        print("disabled " + ", ".join(rest))
        return reload_hint()
    if verb == "add":
        url = rest[0] if re.match(r"(https://|git@|/|\.)", rest[0]) else f"https://github.com/{rest[0]}"
        name = re.sub(r"\.git$", "", url.rstrip("/").split("/")[-1])
        if not re.fullmatch(NAME, name) or not (url.startswith(("/", ".", "git@")) or re.match(r"https://[\w.-]+/\S+$", url)):
            sys.exit("o: use owner/name or a git address")
        dest = CONFIG / "plugins" / name
        if dest.exists():
            sys.exit(f"o: {name} is already added")
        if not confirm(ctx, f"Plugins run code in your terminal. Do you trust {url}?"):
            return 1
        dest.parent.mkdir(parents=True, exist_ok=True)
        if git("clone", "--depth=1", "--quiet", "--", url, str(dest), show=True)[0]:
            return 1
        if not plugin_file(name):
            move_to_trash([str(dest)])
            sys.exit(f"o: {url} is not a zsh plugin (no {name}.plugin.zsh)")
        write("enabled", "\n".join(on + [name] * (name not in on)) + "\n")
        print(f"added and enabled {name}")
        return reload_hint()
    if verb == "rm":
        dest = CONFIG / "plugins" / rest[0]
        if not re.fullmatch(NAME, rest[0]) or not dest.is_dir():
            sys.exit(f"o: {rest[0]} isn't one you added. Built-in ones: o plugin disable {rest[0]}")
        write("enabled", "\n".join(n for n in on if n != rest[0]) + "\n")
        return move_to_trash([str(dest)]) or print(f"removed {rest[0]}") or 0
    sys.exit("o: use: o plugin list, enable, disable, add or rm")


# ---------- themes ----------
def theme_file(name):
    d = omz_dir()
    roots = [d / "custom" / "themes", d / "themes"] if name.startswith("omz/") and d else \
        [] if name.startswith("omz/") else [CONFIG / "themes", ROOT / "themes"]
    base = name[4:] if name.startswith("omz/") else name
    if not re.fullmatch(NAME, base):
        sys.exit(f"o: '{name}' is not a theme name")
    return next((r / f"{base}.zsh-theme" for r in roots if (r / f"{base}.zsh-theme").exists()), None)


def available_themes():
    d = omz_dir()
    mine = {p.stem for r in (CONFIG / "themes", ROOT / "themes") for p in r.glob("*.zsh-theme")}
    return sorted(mine), sorted("omz/" + p.stem for p in (d / "themes").glob("*.zsh-theme")) if d else []


@command("theme", "[list|set|preview]", "change how the prompt looks", GROUP, 0, 2)
def theme(ctx, args):
    verb, name = (args + ["", ""])[:2]
    now = read("theme")
    mine, omz = available_themes()
    if verb in ("", "list"):
        for n in mine + (omz if name == "all" else []):
            print(f"  {'●' if n == now else '○'} {n}")
        if now.startswith("omz/") and name != "all":
            print(f"  ● {now}")
        print(f"\nTry them:  o theme preview      Pick one:  o theme set {mine[0]}      Random:  o theme set random"
              "\nOh My Zsh themes work too:  o theme set omz/agnoster")
        return 0
    if verb == "preview":
        for n in [name] if name else mine:
            f = theme_file(n)
            if not f:
                sys.exit(f"o: no theme called '{n}'")
            print(f"\n{n}", flush=True)
            subprocess.run(["zsh", "-fc", 'O_PREVIEW=1 O_THEME_FILE=$2; source "$1/shell/o.zsh"; print -P -- "${PROMPT}ls -la"',
                            "zsh", str(ROOT), str(f)], env={**os.environ, "O_PREVIEW": "1"})
        return 0
    if verb == "set" and name:
        if name.startswith("omz/"):
            need_omz()
        if name not in ("random", "none") and not theme_file(name):
            sys.exit(f"o: no theme called '{name}'. See: o theme list")
        write("theme", name + "\n")
        print(f"theme is now {name}")
        return reload_hint()
    sys.exit("o: use: o theme list, preview or set <name>")


# ---------- your own commands ----------
def custom_commands():
    d = CONFIG / "commands"
    return {p.name: p for p in sorted(d.iterdir()) if p.is_file() and os.access(p, os.X_OK)
            and re.fullmatch(NAME, p.name)} if d.is_dir() else {}


@command("new", "<name>", "make your own command: a script that runs as  o <name>", GROUP, 1, 1)
def new(ctx, args):
    from .registry import COMMANDS
    name = args[0].lower()
    if not re.fullmatch(NAME, name) or name in COMMANDS:
        sys.exit(f"o: '{name}' is taken or not a usable name")
    p = CONFIG / "commands" / name
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f'#!/bin/zsh\n# Runs when you type: o {name}\n# Words after it arrive as $1, $2 ...\n\necho "hello from {name}"\n')
        p.chmod(0o755)
    print(f"{short(str(p))}\nedit that file, then run:  o {name}")
    if ctx.tty:
        subprocess.run(["open", "-t", str(p)])
    return 0


# ---------- version, update ----------
def installed_by():
    """git (the installer or a checkout), brew or npm. Each one updates and removes itself its own way."""
    if (ROOT / ".git").exists():
        return "git"
    return "brew" if "Cellar" in ROOT.parts else "npm" if "node_modules" in ROOT.parts else "copy"


def stable_root():
    """Homebrew moves every version to a new folder; its opt/ link always points at the current one."""
    if installed_by() == "brew":
        i = ROOT.parts.index("Cellar")
        return Path(*ROOT.parts[:i], "opt", ROOT.parts[i + 1], *ROOT.parts[i + 3:])
    return ROOT


def version():
    return (ROOT / "VERSION").read_text().strip()


@command("version", "", "which version this is", GROUP, safe=True)
def version_(ctx, args):
    rev = git("rev-parse", "--short", "HEAD", cwd=ROOT)[1] if installed_by() == "git" else installed_by()
    print(f"justopen {version()} ({rev})")
    return 0


def pull(d, label):
    if git("remote", "get-url", "origin", cwd=d)[0]:
        print(f"{label}: not installed from the internet, nothing to update")
        return 0
    if git("status", "--porcelain", "--untracked-files=no", cwd=d)[1]:
        print(f"o: {label} has local edits in {short(str(d))}, so it was left alone", file=sys.stderr)
        return 1
    before = git("rev-parse", "HEAD", cwd=d)[1]
    code, msg = git("pull", "--ff-only", "--quiet", cwd=d)
    if code:
        print(f"o: {label} could not update: {msg}", file=sys.stderr)
        return 1
    after = git("rev-parse", "HEAD", cwd=d)[1]
    print(f"{label}: " + ("already up to date" if before == after else "updated"))
    if before != after:
        print(git("log", "--oneline", "--no-decorate", "-n", "10", f"{before}..{after}", cwd=d)[1])
    return 0


@command("update", "[auto|remind|off]", "update now, or choose how updates happen", GROUP, 0, 1)
def update(ctx, args):
    if args:
        if args[0] not in ("auto", "remind", "off"):
            sys.exit("o: use: o update, or o update auto, remind or off")
        write("update_mode", args[0] + "\n")
        print({"auto": "updates install by themselves every 14 days", "remind": "you'll get a reminder every 14 days",
               "off": "no reminders; run  o update  yourself"}[args[0]])
        return 0
    how = {"brew": ["brew", "upgrade", "justopen"], "npm": ["npm", "install", "-g", "justopen@latest"]}.get(installed_by())
    if how:
        print("→ " + " ".join(how), flush=True)
        try:
            bad = int(subprocess.run(how).returncode != 0)
        except OSError:
            sys.exit(f"o: {how[0]} isn't available in this terminal")
    else:
        bad = pull(ROOT, "justopen")
    for d in sorted((CONFIG / "plugins").glob("*/.git")) + sorted((CONFIG / "vendor").glob("*/.git")):
        bad |= pull(d.parent, d.parent.name)
    if not bad:
        write("last_update", f"{int(time.time())}\n")
    return bad


@command("changelog", "", "what changed in each version", GROUP, safe=True)
def changelog(ctx, args):
    print((ROOT / "CHANGELOG.md").read_text())
    return 0


# ---------- setup, doctor, uninstall ----------
def rc_files():
    zdot = Path(os.environ.get("ZDOTDIR") or HOME)
    return {"zsh": zdot / ".zshrc", "bash": HOME / (".bash_profile" if sys.platform == "darwin" else ".bashrc")}


def without_block(text):
    return re.sub(r"\n?" + BLOCK + r"\n?", "\n", text, flags=re.S)


def edit_rc(rc, block):
    rc = rc.resolve()  # keep symlinked dotfiles symlinked
    old = rc.read_text() if rc.exists() else ""
    new = without_block(old) if re.search(BLOCK, old, re.S) else old
    if block:
        new = new.rstrip("\n") + ("\n\n" if new.strip() else "") + block + "\n"
    if new == old:
        return None
    backup = None
    if old:
        backup = rc.with_name(rc.name + time.strftime(".before-o-%Y%m%d-%H%M%S"))
        backup.write_text(old)
        backup.chmod(rc.stat().st_mode & 0o777)
    rc.write_text(new)
    return backup or rc


@command("setup", "[zsh|bash]", "connect o to your terminal", GROUP, 0, 1)
def setup(ctx, args):
    shell = args[0] if args else os.path.basename(os.environ.get("SHELL", "zsh"))
    if shell not in ("zsh", "bash"):
        print(f"o works in {shell}, without the extras. Add this folder to your PATH:\n  {ROOT / 'bin'}")
        return 0
    rc = rc_files()[shell]
    script = shlex.quote(str(stable_root() / "shell" / f"o.{shell}"))
    block = f"{BEGIN}\nif [ -r {script} ]; then source {script}; fi\n{END}"
    has_omz = shell == "zsh" and rc.exists() and re.search(r"^\s*(source|\.)\s.*oh-my-zsh\.sh", rc.read_text(), re.M)
    done = edit_rc(rc, block)
    if shell == "zsh" and not read("theme"):
        write("theme", "none\n" if has_omz else "clean\n")
        write("enabled", "" if has_omz else "\n".join(STARTER_PLUGINS) + "\n")
    if not read("last_update"):
        write("last_update", f"{int(time.time())}\n")
    print(f"{'connected to' if done else 'already connected to'} {short(str(rc))}")
    if done and done != rc.resolve():
        print(f"backup: {short(str(done))}")
    if has_omz:
        print("Oh My Zsh found: keeping its theme and plugins, and adding o on top.")
    print("Open a new terminal window, then type:  o")
    return 0


@command("doctor", "", "check that everything is healthy", GROUP, safe=True)
def doctor(ctx, args):
    bad = 0

    def check(ok, good, fix):
        nonlocal bad
        bad += not ok
        print(f"  {'✓' if ok else '✗'} {good if ok else fix}")
    connected = [s for s, f in rc_files().items() if f.exists() and re.search(BLOCK, f.read_text(), re.S)]
    check(connected, "connected to " + " and ".join(connected), "not connected to your terminal. Run: o setup")
    check(True, f"version {version()} in {short(str(ROOT))}", "")
    missing = [n for n in enabled() if not plugin_file(n)]
    check(not missing, f"{len(enabled())} plugins enabled", f"missing plugins: {', '.join(missing)}. Run: o plugin disable <name>")
    t = read("theme")
    check(t in ("", "none", "random") or theme_file(t), f"theme: {t or 'none'}", f"theme '{t}' is missing. Run: o theme set clean")
    for f in ("shortcuts.json", "workspaces.json", "usage.json"):
        try:
            load(CONFIG / f, {})
        except SystemExit:
            check(False, "", f"{CONFIG / f} is damaged. Fix or delete it")
    check("enabled" in subprocess.run(["mdutil", "-s", "/"], capture_output=True, text=True).stdout.lower(),
          "Spotlight is on, so whole-Mac search works", "Spotlight is off, so  o find  can't search the whole Mac")
    protected = HOME / "Library" / "Safari"
    try:
        os.listdir(protected)
        full = True
    except PermissionError:
        full = False
    except OSError:
        full = True
    print("  ✓ full disk access" if full else
          "  · limited disk access (fine). For everything: o settings privacy → Full Disk Access → add your terminal")
    print("all good" if not bad else f"{bad} thing(s) to fix")
    return bool(bad)


@command("uninstall", "[all]", "remove o (all = your settings too)", GROUP, 0, 1)
def uninstall(ctx, args):
    if args not in ([], ["all"]):
        sys.exit("o: use: o uninstall  or  o uninstall all")
    if not confirm(ctx, "Remove o" + (" and all your o settings" if args else "") + "?"):
        return 1
    for name in load(CONFIG / "workspaces.json", {}):
        if running(name):
            stop(name)
    for rc in rc_files().values():
        if rc.exists() and re.search(BLOCK, rc.read_text(), re.S):
            print(f"cleaned {short(str(rc))} (backup: {short(str(edit_rc(rc, '')))})")
    link = HOME / ".local" / "bin" / "o"
    if link.is_symlink() and Path(os.path.realpath(link)) == ROOT / "bin" / "o":
        link.unlink()
    if args and CONFIG.exists():
        move_to_trash([str(CONFIG)])
    if (ROOT / ".installed").exists():  # written by the installer; a developer's checkout is never touched
        move_to_trash([str(ROOT)])
        print("o was moved to the Trash")
    elif installed_by() in ("brew", "npm"):
        print("Last step:  " + {"brew": "brew uninstall justopen", "npm": "npm uninstall -g justopen"}[installed_by()])
    print("Done. Open a new terminal window." + ("" if args else f" Your settings are still in {short(str(CONFIG))}"))
    return 0
