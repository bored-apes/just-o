"""Turns what you typed into an action."""
import os, re, subprocess, sys
from collections import namedtuple
from urllib.parse import quote_plus

from . import framework, system  # noqa: F401  (they register their commands)
from .core import (CONFIG, DEFAULTS, HOME, LEARNED, SHORTCUTS, USAGE, WORKSPACES, Opener, apps, closest, everything,
                   files, load, match, rank, save, score, shortcut_url, spotlight)
from .names import CASKS, KINDS, NICKS, SITES, find_site, known_app, squash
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
    learned = load(LEARNED, {})
    if learned:
        print("\nRemembered from what you picked")
        for k, (_, _, target) in sorted(learned.items()):
            print(f"  {k:<10} {target.replace(str(HOME), '~', 1)}")
    return 0


@command("apps", "[name]", "every app on this Mac and the short names that open it", OPEN, 0, 9, safe=True, soft=True)
def apps_(ctx, args):
    rows = [i for i in apps() if not args or match(" ".join(args), i) >= 55]
    for _, name, _ in sorted(rows, key=lambda i: i[1].lower()):
        first = "".join(w[0] for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+|\d+", name)).lower()
        nicks = sorted(NICKS["app"].get(name, set()) - {squash(name)} | ({first} if len(first) > 1 else set()), key=len)
        print(f"  {name:<32} {'  '.join(nicks)}")
    return 0


@command("sites", "[name]", "every website o knows and its short names; add words to search it", OPEN, 0, 9, safe=True)
def sites(ctx, args):
    for name, (home, search) in SITES.items():
        if not args or match(" ".join(args), ("site", name, home)) >= 55:
            nicks = sorted(NICKS["site"][name] - {squash(name)}, key=len)
            print(f"  {name:<20} {'  '.join(nicks):<20} {home}{'' if search else '   (no search)'}")
    return 0


@command("add", "<name> <path, url or app>", "save a shortcut; {q} in a url becomes your search words", OPEN, 2, 99)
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
        elif app_named(target, {}, 75):
            target = app_named(target, {}, 75)[2]
        else:
            sys.exit(f"o: '{target}' is not a URL, an app or an existing path.")
    save(SHORTCUTS, {**load(SHORTCUTS, {}), name: target})
    print(f"saved: {name} → {target}")
    return 0


@command("rm", "<name>", "remove a shortcut, or something o remembered", OPEN, 1, 9)
def rm(ctx, args):
    name, mine, learned = " ".join(args).lower(), load(SHORTCUTS, {}), load(LEARNED, {})
    if learned.pop(name, None):
        save(LEARNED, learned)
        print(f"forgot: {name}")
        if name not in shortcuts_now():
            return 0
    if name not in shortcuts_now():
        sys.exit(f"o: no shortcut called '{name}'. (To delete a file: o trash {name})")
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
    print(f"""{bold}justopen - type anything, open anything{off}

  o                       live picker: type to filter, arrows, Enter
  o vsc                   open an app by name, short name or initials (o apps lists them)
  o vsc portfolio         open a project, file or page with that app; either order works
  o portfolio             open a file, folder or project by name
  o report.pdf in preview open it with a certain app
  o github.com  o 3000    open a website, or localhost:3000
  o youtube               open a site; o youtube lofi beats searches it (o sites lists them)
  o chrome gmail          open a site in a certain browser
  o gmail, teams, vsc     open several things at once""")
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
        rows += [(n, "app") for i in apps() for n in NICKS["app"].get(i[1], ())]
        rows += [(squash(n), "site") for n in SITES]
        rows = list({n.lower(): (n, h) for n, h in reversed(rows)}.values())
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
        elif not c and n == 2 and cmd not in IN_SHELL:
            app = app_named(cmd, {})
            if app and KINDS.get(app[1]) == "b":
                rows = [(squash(s), "site") for s in SITES]
            elif app:
                rows = [(w, "workspace") for w in load(WORKSPACES, {})]
                rows += [(f, "") for f in dict.fromkeys(f for k, f, _ in files() if k == "folder")][:500]
    for name, text in rows:
        print(name.replace(":", "\\:") + (":" + text if text else ""))
    return 0


# ---------- working out what the words mean ----------
SMALL_WORDS = ("in", "with", "on", "using")
DOMAIN = r"(localhost|[\w-]+(\.[\w-]+)*\.[a-z]{2,})(:\d+)?(/\S*)?"


def app_named(words, usage, least=98):
    """The installed app with this name, nickname or initials."""
    mine = shortcuts_now().get(words.lower(), "")
    if mine.endswith(".app"):
        return "app", os.path.basename(mine)[:-4], mine
    best = rank(words, apps(), usage, 1)
    return best[0][0] if best and match(words, best[0][0]) >= least else None


def split_app(argv, usage):
    """(app, the other words, sure) from "edutech in vsc", "vsc edutech" or "edutech vsc"."""
    for i in range(len(argv) - 2, 0, -1):
        if argv[i].lower() in SMALL_WORDS:
            app = app_named(" ".join(argv[i + 1:]), usage, 55)
            if app:
                return app, argv[:i], True
    for i in range(min(3, len(argv) - 1), 0, -1):
        app = app_named(" ".join(argv[:i]), usage, 75)
        if app and (match(" ".join(argv[:i]), app) != 85 or KINDS.get(app[1])):
            rest = argv[i:]
            return app, rest[1:] if len(rest) > 1 and rest[0].lower() in SMALL_WORDS else rest, True
    app = app_named(argv[-1], usage) if len(argv) > 1 else None
    return (app, argv[:-1], False) if app and KINDS.get(app[1]) else (None, argv, False)


def web_address(text):
    if re.match(r"https?://", text, re.I):
        return text
    if re.fullmatch(r":?\d{4,5}", text):
        return "http://localhost:" + text.lstrip(":")
    if re.fullmatch(DOMAIN, text, re.I):
        return ("http://" if text.startswith("localhost") else "https://") + text
    return None


def site_and_words(argv):
    """("YouTube", "lofi beats") from "youtube lofi beats"."""
    for i in range(min(3, len(argv)), 0, -1):
        name = find_site(" ".join(argv[:i]))
        if name:
            return name, " ".join(argv[i:])
    return None, ""


def open_with(app, argv, ctx, shortcuts, sure):
    """Open a project, file or page with one app. None means nothing fits."""
    do, text = ctx.do, " ".join(argv)
    browser, projects = KINDS.get(app[1]) == "b", KINDS.get(app[1]) == "p"
    spaces = load(WORKSPACES, {})
    if text.lower() in spaces:
        return do.path(spaces[text.lower()]["dir"], app)
    path = os.path.expanduser(text)
    if os.path.exists(path):
        return do.path(path, app)
    if re.match(r"https?://", text, re.I):
        return do.url(text, app=app)
    word, target = argv[0].lower(), shortcuts.get(argv[0].lower(), "")
    if target and (len(argv) == 1 or "{q}" in target):
        if not re.match(r"[a-z][\w+.-]*:", target, re.I):
            return do.path(target, app)
        if browser:
            return do.url(shortcut_url(target, " ".join(argv[1:])), app=app)
    if browser:
        name, words = site_and_words(argv)
        if name and (not words or SITES[name][1]):
            return do.site(name, words, app)
    pool = files()
    if KINDS.get(app[1]) == "":  # Teams, Docker and the like cannot open a folder
        pool = [i for i in pool if i[0] == "file"]
    for group in ([i for i in pool if i[0] == "folder"], pool) if projects else (pool,):
        hits = rank(text, group, ctx.usage, 1)
        if hits and match(text, hits[0][0]) >= (95 if browser else 55):
            return do.path(hits[0][0][2], app)
    if browser:
        return do.url(web_address(text) or DEFAULTS["g"].replace("{q}", quote_plus(text)), app=app)
    if not sure:
        return None
    if not pool or not any(i[0] == "folder" for i in pool):
        return None
    wider = [i for i in spotlight(text) if not projects or i[0] == "folder"]
    if wider and score(text, wider[0][1]) >= 95 and "/node_modules/" not in wider[0][2]:
        return do.path(wider[0][2], app)
    guess = closest(text, [n for k, n, _ in pool if k == "folder"])
    if guess:
        print(f"{text} → {guess}")
        return do.path(next(p for k, n, p in pool if n == guess and k == "folder"), app)
    return None


def open_words(argv, ctx, shortcuts):
    do, usage, tty, text = ctx.do, ctx.usage, ctx.tty, " ".join(argv).strip()
    argv = text.split()  # so "vsc edutech" in quotes works too
    spaces, first, rest = load(WORKSPACES, {}), argv[0].lower(), " ".join(argv[1:])
    if text.lower() in spaces:
        return do.item(("workspace", text.lower(), None))
    if len(argv) > 2 and argv[-2].lower() in SMALL_WORDS:  # o youtube lofi in safari
        app = app_named(argv[-1], usage, 75)
        if app and KINDS.get(app[1]) == "b":
            return open_with(app, argv[:-2], ctx, shortcuts, True)
    ours = first in DEFAULTS and first not in load(SHORTCUTS, {})
    if ours and rest and find_site(first) and SITES[find_site(first)][1]:
        return do.site(find_site(first), rest)
    if first in shortcuts and (not rest or "{q}" in shortcuts[first]):
        # the app itself beats a shortcut that merely came with o, unless there are words to search for
        app = app_named(first, usage) if not rest and ours else None
        return do.item(app or ("shortcut", first, shortcuts[first]), rest)

    if re.match(r"https?://", text, re.I) and " " not in text:
        return do.url(text)
    if (text in (".", "..") or "/" in text or text.startswith("~")) and os.path.exists(os.path.expanduser(text)):
        return do.path(text)
    if re.fullmatch(r":?\d{4,5}", text):
        return do.url(web_address(text))
    if re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", text):
        return do.url("mailto:" + text)

    # vsc .   code ../api   finder ~/Downloads
    if any(re.match(r"(\.{1,2}|~)?/|(\.{1,2}|~)$", w) for w in argv[1:]):
        app, others, _ = split_app(argv, usage)
        if app and os.path.exists(os.path.expanduser(" ".join(others))):
            return do.path(" ".join(others), app)

    # one thing, by its exact name or nickname
    app = app_named(text, usage)
    if app:
        return do.item(app)
    site, words = site_and_words(argv)
    if site and not words:
        return do.site(site)
    learned = load(LEARNED, {}).get(text.lower())
    if learned and (learned[0] == "site" or os.path.exists(learned[2])):
        return do.item(tuple(learned))

    # commands and workspaces only run when typed exactly, never from a fuzzy guess
    pool = [i for i in everything(shortcuts) if i[0] not in ("command", "workspace")]
    hits = rank(text, pool, usage)
    best = match(text, hits[0][0]) if hits else 0
    if len(argv) > 1 and best < 95:
        parts = [p.strip() for p in re.split(r",\s+", text) if p.strip(" ,")]
        if len(parts) > 1 and not site_and_words(parts[0].split())[1]:  # o youtube, gmail, teams
            return max([open_words(p.split(), ctx, shortcuts) for p in parts])
        if site and SITES[site][1]:
            return do.site(site, words)
        whole = hits and squash(text) in squash(hits[0][0][1])  # a file really called "docker notes"
        app, others, sure = split_app(argv, usage) if not whole else (None, argv, False)
        done = open_with(app, others, ctx, shortcuts, sure) if app else None
        if done is not None:
            return done
        missing = known_app(argv[0])
        if missing and KINDS[missing] and best < 55 and not app:
            return not_installed(missing)
        if app and sure and best < 55 and not tty:
            print(f"o: found {app[1]}, but nothing called '{' '.join(others)}'.", file=sys.stderr)
            return 1
    if best < 100 and re.fullmatch(DOMAIN, text, re.I):
        return do.url(web_address(text))
    if best >= 55:
        return do.item(hits[0][0])
    missing = known_app(text)
    if missing:
        return not_installed(missing)

    wider = spotlight(text)  # nothing nearby: look across the whole Mac
    if not any(score(text, i[1]) >= 95 for i in wider):
        site = closest(argv[0], SITES) if rest else None
        if site and SITES[site][1]:
            print(f"{argv[0]} → {site}")
            return do.site(site, rest)
        names = {n: (k, n, t) for k, n, t in reversed(pool) if k in ("app", "site", "folder")}
        guess = closest(text, names)
        if guess:
            print(f"{text} → {guess}")
            return do.item(names[guess])
    if tty:
        choice = picker(wider, usage, keep_order=True) if wider else picker(pool, usage, text)
        if not choice:
            return 0
        if choice[0] in ("app", "site", "file", "folder") and not do.dry:
            save(LEARNED, {**load(LEARNED, {}), text.lower(): choice})
            print(f"remembered: o {text}   (forget it with: o rm {text})")
        return do.item(choice)
    print(f"o: nothing clearly matches '{text}'.", file=sys.stderr)
    for kind, name, path in (wider or [h[0] for h in hits])[:5]:
        print(f"   {kind}: {path.replace(str(HOME), '~', 1)}", file=sys.stderr)
    return 1


def not_installed(name):
    how = f" Get it with: o install {CASKS[name]}" if CASKS[name] else ""
    print(f"o: {name} is not installed.{how}", file=sys.stderr)
    return 1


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

    return open_words(argv, ctx, shortcuts)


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
