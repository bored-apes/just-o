"""Storage, search, ranking and opening things."""
import ast, difflib, json, operator, os, re, subprocess, sys
from pathlib import Path
from urllib.parse import quote_plus

from .names import SITES, nicknamed, squash

HOME = Path.home()
ROOT = Path(__file__).resolve().parents[2]
CONFIG = Path(os.environ.get("O_CONFIG") or HOME / ".config" / "o")
SHORTCUTS, USAGE = CONFIG / "shortcuts.json", CONFIG / "usage.json"
LEARNED = CONFIG / "learned.json"  # what you picked last time for the same words
WORKSPACES, RUN_DIR = CONFIG / "workspaces.json", CONFIG / "run"
EDITORS = ["Cursor", "Visual Studio Code", "Zed", "Sublime Text"]
SERVER_WAIT = 60  # seconds to wait for a dev server to answer
APP_DIRS = ["/Applications", "/Applications/Utilities", "/System/Applications",
            "/System/Applications/Utilities", str(HOME / "Applications")]
FILE_ROOTS = [HOME / "Desktop", HOME / "Documents", HOME / "Downloads"]
MAX_DEPTH = 4
MAX_FILES = 40000
SKIP = {"node_modules", "__pycache__", "venv", "dist", "build", "Pods", "DerivedData", "target"}
BUNDLES = (".app", ".xcodeproj", ".xcworkspace", ".photoslibrary", ".framework", ".bundle")
# Opening these would run or install something, so show them in Finder instead.
RUNNABLE = (".app", ".command", ".tool", ".sh", ".pkg", ".mpkg", ".terminal", ".workflow",
            ".scpt", ".jar", ".py", ".webloc", ".inetloc", ".fileloc", ".mobileconfig")
DEFAULTS = {
    "g": "https://www.google.com/search?q={q}",
    "yt": "https://www.youtube.com/results?search_query={q}",
    "gh": "https://github.com/search?q={q}",
    "maps": "https://www.google.com/maps/search/{q}",
    "wiki": "https://en.wikipedia.org/w/index.php?search={q}",
    "so": "https://stackoverflow.com/search?q={q}",
    "claude": "https://claude.ai/new?q={q}",
    "gmail": "https://mail.google.com",
    "cal": "https://calendar.google.com",
    "dl": "~/Downloads",
}


# ---------- storage ----------
def load(path, default):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default
    except ValueError:
        sys.exit(f"o: {path} is not valid JSON. Fix or delete it.")


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


# ---------- things that can be opened: (kind, name, target) ----------
def apps():
    found = {"Finder": "/System/Library/CoreServices/Finder.app"}
    if os.path.isdir("/System/Cryptexes/App/System/Applications/Safari.app"):
        found["Safari"] = "/System/Cryptexes/App/System/Applications/Safari.app"
    for d in APP_DIRS:
        if os.path.isdir(d):
            for e in os.scandir(d):
                if e.name.endswith(".app"):
                    found[e.name[:-4]] = e.path
                elif not e.name.startswith(".") and e.is_dir():  # Adobe, Chrome web apps and others use a subfolder
                    try:
                        inside = os.listdir(e.path)
                    except OSError:
                        continue
                    for n in inside:
                        if n.endswith(".app"):
                            found.setdefault(n[:-4], os.path.join(e.path, n))
    return [("app", n, p) for n, p in found.items()]


def files():
    out = []
    queue = [(str(r), 1) for r in FILE_ROOTS]
    while queue and len(out) < MAX_FILES:  # breadth first, so shallow items always make it
        folder, depth = queue.pop(0)
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        for e in entries:
            if e.name.startswith(".") or e.name in SKIP:
                continue
            is_dir = e.is_dir(follow_symlinks=False) and not e.name.endswith(BUNDLES)
            out.append(("folder" if is_dir else "file", e.name, e.path))
            if is_dir and depth < MAX_DEPTH:
                queue.append((e.path, depth + 1))
    return out


def simple_commands():
    from .registry import COMMANDS
    from .framework import custom_commands
    return ([(c.name, c.help) for c in COMMANDS.values() if c.min == 0 and c.listed]
            + [(n, "your command") for n in custom_commands()])


def spotlight(words, content=False, limit=400):
    """Search the whole Mac with Spotlight. Everyday files come before system ones."""
    q = re.sub(r'([\\"*])', r"\\\1", words)
    query = f'kMDItemTextContent == "{q}"cd' if content else f'kMDItemFSName == "*{q}*"cd'
    try:
        out = subprocess.run(["mdfind", query], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    paths = out.splitlines()

    def noise(p):
        return ((not p.startswith(str(HOME))) + 2 * bool(re.search(r"/(Library|node_modules|\.[^/]+|site-packages|private)/", p)),
                -score(words, os.path.basename(p)), p.count("/"))
    paths.sort(key=noise)
    return [("folder" if os.path.isdir(p) and not p.endswith(BUNDLES) else "file", os.path.basename(p), p)
            for p in paths[:limit]]


def everything(shortcuts):
    return ([("workspace", k, w["dir"]) for k, w in load(WORKSPACES, {}).items()]
            + [("shortcut", k, v) for k, v in shortcuts.items()] + apps()
            + [("site", n, home) for n, (home, _) in SITES.items()]
            + [("command", n, d) for n, d in simple_commands()] + files())


# ---------- matching ----------
KIND_BONUS = {"workspace": 35, "shortcut": 30, "app": 25, "folder": 3, "command": 5, "site": 0, "find": 0, "file": 0}


CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")


def score(query, name):
    q, n = query.lower(), name.lower()
    if q == n or q == os.path.splitext(n)[0]:
        return 100
    words = [w for w in re.split(r"[\s._-]+", CAMEL.sub(" ", name).lower()) if w]
    sq, sn = squash(q), squash(n)
    if sq and sq == sn:  # vs-code = VS Code
        return 95
    if n.startswith(q):
        return 85
    if q in words:
        return 80
    if q == "".join(w[0] for w in words) and len(q) > 1:
        return 75
    if any(w.startswith(q) for w in words):
        return 70
    parts = q.split()
    if len(parts) > 1 and all(any(w.startswith(p) for w in words) for p in parts):
        return 68
    if len(sq) > 2 and sn.startswith(sq):
        return 65
    if q in n:
        return 55
    if len(parts) > 1 and all(p in sn for p in parts):
        return 55 if min(map(len, parts)) > 1 else 50
    it = iter(n)
    if len(q) > 2 and all(c in it for c in q):
        return 20
    return 0


def match(query, item):
    """score(), plus the nicknames of well-known apps and sites."""
    s = score(query, item[1])
    return 98 if s < 98 and nicknamed(item[0], query, item[1]) else s


def closest(query, names):
    """The one name this was probably a typo of."""
    by = {squash(n): n for n in names}
    hit = difflib.get_close_matches(squash(query), by, 1, 0.8) if len(squash(query)) > 3 else []
    return by[hit[0]] if hit else None


def rank(query, items, usage, limit=50):
    hits = []
    for kind, name, target in items:
        s = match(query, (kind, name)) if query else 1
        if s:
            s += KIND_BONUS[kind] + min(usage.get(target, 0), 10)
            depth = target.count("/") if kind in ("file", "folder") else 0
            hits.append((-s, depth, len(name), name.lower(), (kind, name, target), s))
    hits.sort(key=lambda h: h[:4])
    return [(h[4], h[5]) for h in hits[:limit]]


# ---------- calculator ----------
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
       ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Pow: operator.pow}


def calc(text):
    def ev(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(a) > 1e6 or abs(b) > 100):
                raise ValueError("too big")
            return OPS[type(n.op)](a, b)
        raise ValueError("not arithmetic")
    return ev(ast.parse(text.replace("^", "**").strip(), mode="eval").body)


# ---------- opening ----------
def shortcut_url(target, words):
    if "{q}" in target and not words:  # "o yt" alone opens the site itself
        target = re.match(r"[^/]+//[^/]+|.*", target).group()
    return target.replace("{q}", quote_plus(words))


class Opener:
    def __init__(self, dry, usage):
        self.dry, self.usage = dry, usage

    def run(self, cmd, label, key=None):
        if self.dry:
            print(f"would open: {label}")
            return 0
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            print(f"o: could not open {label}: {r.stderr.strip()}", file=sys.stderr)
            return 1
        print(f"→ {label}")
        if key:
            self.usage[key] = self.usage.get(key, 0) + 1
            save(USAGE, self.usage)
        return 0

    def url(self, url, key=None, app=None):
        if app:
            return self.run(["open", "-a", app[2], url], f"{url} in {app[1]}", key)
        return self.run(["open", url], url, key)

    def site(self, name, words="", app=None):
        home, search = SITES[name]
        if name == "GitHub" and re.fullmatch(r"[\w-]+/[\w.-]+", words):  # o gh owner/repo
            return self.url(f"{home}/{words}", home, app)
        return self.url(search.replace("{q}", quote_plus(words)) if words and search else home, home, app)

    def path(self, path, app=None):
        path = os.path.abspath(os.path.expanduser(path))
        label = path.replace(str(HOME), "~", 1)
        if app:
            return self.run(["open", "-a", app[2], path], f"{label} in {app[1]}", path)
        is_app = path.endswith(".app") and {os.path.dirname(path), os.path.dirname(os.path.dirname(path))} & set(APP_DIRS)
        runnable = path.lower().endswith(RUNNABLE) or (os.path.isfile(path) and os.access(path, os.X_OK))
        if runnable and not is_app:
            return self.run(["open", "-R", path], f"{label} (shown in Finder, not run)", path)
        return self.run(["open", path], label, path)

    def item(self, item, words=""):
        kind, name, target = item
        if kind == "app":
            return self.run(["open", target], name, target)
        if kind in ("command", "find"):
            from .cli import main
            return main((["-n"] if self.dry else []) + (["find", target] if kind == "find" else [name]))
        if kind == "workspace":
            from .workspaces import start
            return start(name, load(WORKSPACES, {})[name], self)
        if kind == "site":
            return self.site(name, words)
        if kind == "web":
            return self.url(target)
        if kind == "shortcut":
            if re.match(r"[a-z][\w+.-]*:", target, re.I):
                return self.url(shortcut_url(target, words), item[2])
            return self.path(target)
        return self.path(target)
