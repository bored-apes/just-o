"""Turns what you typed into an action."""
import os, re, subprocess, sys
from collections import namedtuple

from . import framework, system  # noqa: F401  (they register their commands)
from .core import (CONFIG, DEFAULTS, HOME, SHORTCUTS, USAGE, WORKSPACES, Opener, apps, everything, files, load,
                   rank, save, score, spotlight)
from .picker import picker
from .registry import COMMANDS, command
from .workspaces import workspace_command

Context = namedtuple("Context", "do yes tty usage")
OPEN, WORK = "Shortcuts", "Workspaces: editor + server + tabs in one word"
IN_SHELL = {  # done by the shell integration, listed here for help and completion
    "cd": ("<name>", "jump to any folder by part of its name"),
    "mkcd": ("<name>", "make a folder and go into it"),
    "alias": ("[word]", "list your terminal aliases"),
    "reload": ("", "restart the terminal with new settings"),
}


def shortcuts_now():
    return {k: v for k, v in {**DEFAULTS, **load(SHORTCUTS, {})}.items() if v}  # null = removed default


for _name, _args, _help, _min, _max in (
        ("start", "<project>", "set a project up the first time and launch it; after that just: o <project>", 1, 1),
        ("stop", "[name]", "stop its server (no name = all of them)", 0, 99),
        ("logs", "[name]", "watch its server's output", 0, 1),
        ("ws", "[...]", "list them; ws <name> add <url>, ws <name> run <cmd>, ws rm <name>, ws edit", 0, 99)):
    command(_name, _args, _help, WORK, _min, _max)(
        lambda ctx, args, _n=_name: workspace_command(_n, args, ctx.do, ctx.usage, ctx.tty))
COMMANDS.update({k: COMMANDS[k]._replace(safe=True) for k in ("start", "stop", "logs")})  # they preview themselves


@command("list", "", "show your shortcuts", OPEN, safe=True)
def list_(ctx, args):
    for k, v in sorted(shortcuts_now().items()):
        print(f"  {k:<10} {v}")
    return 0


@command("add", "<name> <path or url>", "save a shortcut; {q} in a url becomes your search words", OPEN, 2, 99)
def add(ctx, args):
    name, target = args[0].lower(), " ".join(args[1:])
    if name in COMMANDS or name in IN_SHELL or name.startswith("-"):
        sys.exit(f"o: '{name}' is a built-in command, pick another name.")
    if not re.match(r"[a-z][\w+.-]*:", target, re.I):
        p = os.path.abspath(os.path.expanduser(target))
        if os.path.exists(p):
            target = p
        elif re.match(r"[\w-]+(\.[\w-]+)+(/|$)", target):
            target = "https://" + target
        else:
            sys.exit(f"o: '{target}' is not a URL or an existing path.")
    save(SHORTCUTS, {**load(SHORTCUTS, {}), name: target})
    print(f"saved: {name} → {target}")
    return 0


@command("rm", "<name>", "remove a shortcut", OPEN, 1, 1)
def rm(ctx, args):
    name, mine = args[0].lower(), load(SHORTCUTS, {})
    if name not in shortcuts_now():
        sys.exit(f"o: no shortcut called '{name}'. (To delete a file: o trash {args[0]})")
    mine.pop(name, None)
    if name in DEFAULTS:
        mine[name] = None
    save(SHORTCUTS, mine)
    print(f"removed shortcut: {name}")
    return 0


@command("help", "[command]", "this page", OPEN, 0, 1, safe=True, listed=False)
def help_(ctx, args):
    bold, dim, off = ("\033[1m", "\033[2m", "\033[0m") if sys.stdout.isatty() else ("", "", "")
    if args:
        c = COMMANDS.get(args[0])
        a, h = (c.args, c.help) if c else IN_SHELL.get(args[0]) or sys.exit(f"o: no command called '{args[0]}'")
        print(f"o {args[0]} {a}\n  {h}")
        return 0
    print(f"""{bold}just-o - type anything, open anything{off}

  o                       live picker: type to filter, arrows, Enter
  o safari                open an app ("vsc" finds Visual Studio Code)
  o portfolio             open a file, folder or project by name
  o report.pdf in preview open it with a certain app
  o github.com  o 3000    open a website, or localhost:3000
  o yt lofi beats         search a site (o list shows them all)""")
    groups = {}
    for c in COMMANDS.values():
        if c.listed:
            groups.setdefault(c.group, []).append((c.name, c.args, c.help))
    groups[system.FIND] += [(n, *IN_SHELL[n]) for n in ("cd", "mkcd")]
    groups[framework.GROUP] += [(n, *IN_SHELL[n]) for n in ("alias", "reload")]
    for g in (OPEN, WORK, system.FIND, system.MAC, system.PROC, system.TOOLS, framework.GROUP):
        print(f"\n{bold}{g}{off}")
        for n, a, h in groups[g]:
            print(f"  o {(n + ' ' + a).strip():<28} {dim}{h}{off}")
    mine = framework.custom_commands()
    if mine:
        print(f"\n{bold}Your commands{off}\n  " + "  ".join("o " + n for n in mine))
    print(f"\n{dim}o -n <anything> shows what would happen without doing it.  o -y skips the question.{off}")
    return 0


# ---------- for the shell integration ----------
def jump_target(query):
    """Where `o cd` goes: a path, a workspace, a folder you visit often, then any folder."""
    path = os.path.abspath(os.path.expanduser(query or "~"))
    if not query or os.path.isdir(path):
        return path
    spaces = load(WORKSPACES, {})
    if query.lower() in spaces:
        return spaces[query.lower()]["dir"]
    log = CONFIG / "dirs"
    try:
        visits = log.read_text(errors="replace").splitlines()
    except OSError:
        visits = []
    if len(visits) > 5000:
        visits = visits[-2000:]
        log.write_text("\n".join(visits) + "\n")
    count = {}
    for i, d in enumerate(visits):
        count[d] = count.get(d, 0) + 1 + i / len(visits)  # recent visits weigh more
    been = [(score(query, os.path.basename(d)) + min(n, 30), d) for d, n in count.items()
            if score(query, os.path.basename(d)) >= 55 and os.path.isdir(d)]
    if been:
        return max(been)[1]
    for pool in (lambda: files(), lambda: spotlight(query)):
        hits = rank(query, [i for i in pool() if i[0] == "folder"], {}, 1)
        if hits and score(query, hits[0][0][1]) >= 50:
            return hits[0][0][2]
    return None


def complete(words):
    """One candidate per line, `name:description`, for the words typed so far."""
    if len(words) <= 1:
        rows = [(n, c.help) for n, c in COMMANDS.items()] + [(n, h) for n, (_, h) in IN_SHELL.items()]
        rows += [(n, "workspace") for n in load(WORKSPACES, {})] + [(n, "shortcut") for n in shortcuts_now()]
        rows += [(n, "your command") for n in framework.custom_commands()] + [(n, "app") for _, n, _ in apps()]
    else:
        cmd, n = words[0], len(words)
        c = COMMANDS.get(cmd)
        rows = []
        if cmd == "plugin" and n > 2:
            mine, omz = framework.available_plugins()
            rows = [(p, "") for p in (framework.enabled() if words[1] in ("disable", "rm") else mine + omz)]
        elif cmd == "theme" and n > 2:
            mine, omz = framework.available_themes()
            rows = [(t, "") for t in mine + omz + ["random", "none"]]
        elif cmd == "plugin":
            rows = [(v, "") for v in ("list", "enable", "disable", "add", "rm")]
        elif cmd == "theme":
            rows = [(v, "") for v in ("list", "set", "preview")]
        elif cmd in ("stop", "logs", "ws"):
            rows = [(w, "workspace") for w in load(WORKSPACES, {})]
        elif cmd == "rm":
            rows = [(s, "") for s in shortcuts_now()]
        elif cmd == "settings":
            rows = [(p, "") for p in system.PANES]
        elif cmd == "help":
            rows = [(k, v.help) for k, v in COMMANDS.items()]
        elif c and re.fullmatch(r"\[?[a-z]+(\|[a-z]+)+\]?", c.args):
            rows = [(v, "") for v in c.args.strip("[]").split("|")]
    for name, text in rows:
        print(name.replace(":", "\\:") + (":" + text if text else ""))
    return 0


# ---------- main ----------
def main(argv):
    dry = yes = False
    while argv and argv[0] in ("-n", "--dry-run", "-y", "--yes"):
        dry, yes, argv = dry or "n" in argv[0].replace("--yes", ""), yes or argv[0] in ("-y", "--yes"), argv[1:]
    if argv and argv[0] in ("-h", "--help"):
        argv = ["help"]
    if argv and argv[0] in ("-v", "--version"):
        argv = ["version"]
    if argv and argv[0] == "_complete":
        return complete(argv[1:])
    if argv and argv[0] == "_path":
        d = jump_target(" ".join(argv[1:]))
        print(d or f"o: no folder matches '{' '.join(argv[1:])}'", file=sys.stdout if d else sys.stderr)
        return 0 if d else 1
    checkup = argv[:1] == ["doctor"]  # has to run even when a settings file is damaged
    usage = {} if checkup else load(USAGE, {})
    do = Opener(dry, usage)
    tty = sys.stdin.isatty() and sys.stdout.isatty()
    ctx = Context(do, yes, tty, usage)
    shortcuts = {} if checkup else shortcuts_now()

    if not argv:
        if not tty:
            return help_(ctx, [])
        choice = picker(everything(shortcuts), usage)
        return do.item(choice) if choice else 0

    cmd, rest = argv[0], argv[1:]
    text = " ".join(argv).strip()
    if not text:
        return 0

    c = COMMANDS.get(cmd)
    if c and c.min <= len(rest) <= c.max:
        if dry and not c.safe:
            print(f"would run: o {text}")
            return 0
        return c.func(ctx, rest)
    if c and not c.soft:
        sys.exit(f"o: use it like: o {c.name} {c.args}\n   {c.help}")
    if cmd in IN_SHELL and (rest or cmd != "alias"):
        sys.exit(f"o: '{cmd}' needs the terminal integration. Run: o setup, then open a new window.")
    mine = framework.custom_commands()
    if cmd in mine:
        if dry:
            print(f"would run: {mine[cmd]}")
            return 0
        return subprocess.run([str(mine[cmd]), *rest]).returncode

    spaces = load(WORKSPACES, {})
    if text.lower() in spaces:
        return do.item(("workspace", text.lower(), None))
    # shortcut, with optional search words
    if cmd.lower() in shortcuts and (not rest or "{q}" in shortcuts[cmd.lower()]):
        return do.item(("shortcut", cmd.lower(), shortcuts[cmd.lower()]), " ".join(rest))

    # "<thing> in <app>"
    app = None
    if len(argv) >= 3 and "in" in argv[1:-1]:
        i = len(argv) - 1 - argv[::-1].index("in")
        best = rank(" ".join(argv[i + 1:]), apps(), usage, 1)
        if best and score(" ".join(argv[i + 1:]), best[0][0][1]) >= 55:
            app, text = best[0][0], " ".join(argv[:i])
            if text.lower() in spaces:
                text = spaces[text.lower()]["dir"]
            elif text.lower() in shortcuts:
                text = shortcuts[text.lower()]

    if re.match(r"https?://", text, re.I):
        return do.run(["open", "-a", app[2], text], f"{text} in {app[1]}") if app else do.url(text)
    if text in (".", "..") or "/" in text or text.startswith("~"):
        if os.path.exists(os.path.expanduser(text)):
            return do.path(text, app)
    if re.fullmatch(r":?\d{4,5}", text):
        return do.url("http://localhost:" + text.lstrip(":"))

    pool = files() if app else everything(shortcuts)
    # commands and workspaces only run when typed exactly, never from a fuzzy guess
    pool = [i for i in pool if i[0] not in ("command", "workspace")]
    hits = rank(text, pool, usage)
    exact = bool(hits) and score(text, hits[0][0][1]) == 100
    if not exact and re.fullmatch(r"(localhost|[\w-]+(\.[\w-]+)*\.[a-z]{2,})(:\d+)?(/\S*)?", text, re.I):
        return do.url(("http://" if text.startswith("localhost") else "https://") + text)

    if hits and score(text, hits[0][0][1]) >= 55:
        return do.path(hits[0][0][2], app) if app else do.item(hits[0][0])
    wider = spotlight(text)  # nothing nearby: look across the whole Mac
    if tty:
        choice = picker(wider, usage, keep_order=True) if wider else picker(pool, usage, text)
        if not choice:
            return 0
        if app and choice[0] in ("file", "folder"):
            return do.path(choice[2], app)
        return do.item(choice)
    print(f"o: nothing clearly matches '{text}'.", file=sys.stderr)
    for kind, name, path in (wider or [h[0] for h in hits])[:5]:
        print(f"   {kind}: {path.replace(str(HOME), '~', 1)}", file=sys.stderr)
    return 1


def run():
    if sys.platform != "darwin":
        sys.exit("o: only macOS is supported for now.")
    try:
        return main(sys.argv[1:])
    except KeyboardInterrupt:
        print()
        return 130
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0
