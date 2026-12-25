"""Commands that control the Mac: files, processes, hardware, everyday tools."""
import glob, os, re, shutil, signal, subprocess, sys, time
from pathlib import Path

from .core import HOME, RUN_DIR, calc, load, match, rank, save, score, spotlight
from .picker import picker
from .registry import command
from .workspaces import running, started_at

FIND, MAC, PROC, TOOLS = "Find and files", "Control the Mac", "Processes and network", "Everyday tools"


def out(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def quiet(cmd, done):
    """Run something; print `done` or the real error."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except OSError as e:
        print(f"o: {e}", file=sys.stderr)
        return 1
    if r.returncode:
        err = r.stderr.strip()
        print(f"o: {err or 'failed'}", file=sys.stderr)
        if "-1743" in err or "not allowed" in err.lower() or "-25211" in err:
            print("   macOS blocked this. Allow your terminal under: o settings privacy", file=sys.stderr)
        return 1
    print(done)
    return 0


def script(source, *args):
    """osascript with values passed as arguments, never pasted into the script."""
    return ["osascript", "-e", "on run argv", "-e", source, "-e", "end run", *args]


def confirm(ctx, question):
    if ctx.yes:
        return True
    if not ctx.tty:
        sys.exit("o: this needs a yes. Run it in a terminal, or add -y:  o -y ...")
    try:
        return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        print()
        return False


def expand(args):
    """Paths, with wildcards (the zsh integration passes them through untouched)."""
    paths = []
    for a in args:
        p = os.path.abspath(os.path.expanduser(a))
        found = [p] if os.path.lexists(p) else sorted(glob.glob(p))
        if not found:
            sys.exit(f"o: no such file: {a}")
        paths += found
    return paths


def short(p):
    return p.replace(str(HOME), "~", 1) if p.startswith(str(HOME)) else p


def size(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1000


# ---------- find and files ----------
def choose(ctx, hits, nothing):
    if not hits:
        print(nothing)
        return 1
    if not ctx.tty:
        print("\n".join(h[2] for h in hits[:50]))
        return 0
    pick = picker(hits, {}, keep_order=True)
    return ctx.do.item(pick) if pick else 0


@command("find", "<name>", "find a file or folder by name, anywhere on this Mac", FIND, 1, 99, safe=True)
def find(ctx, args):
    return choose(ctx, spotlight(" ".join(args)), "nothing on this Mac has that name")


@command("search", "<words>", "find files that contain these words", FIND, 1, 99, safe=True)
def search(ctx, args):
    return choose(ctx, spotlight(" ".join(args), content=True), "no file contains that")


@command("recent", "", "files you used in the last 3 days", FIND, safe=True)
def recent(ctx, args):
    paths = out("mdfind", "-onlyin", str(HOME),
                "kMDItemLastUsedDate >= $time.today(-3) && kMDItemContentType != public.folder").splitlines()
    paths = [p for p in paths if "/Library/" not in p and os.path.exists(p) and not p.endswith(".app")]
    paths.sort(key=os.path.getmtime, reverse=True)
    return choose(ctx, [("file", os.path.basename(p), p) for p in paths[:200]], "nothing recent")


@command("big", "[folder]", "the 20 biggest files in a folder", FIND, 0, 1, safe=True)
def big(ctx, args):
    root, sizes = expand(args or ["."])[0], []
    for folder, _, names in os.walk(root):
        for n in names:
            p = os.path.join(folder, n)
            try:
                sizes.append((os.lstat(p).st_blocks * 512, p))
            except OSError:
                pass
    for n, p in sorted(sizes, reverse=True)[:20]:
        print(f"{size(n):>9}  {os.path.relpath(p, root)}")
    return 0


@command("reveal", "<path>", "show a file in Finder", FIND, 1, 1)
def reveal(ctx, args):
    p = expand(args)[0]
    return quiet(["open", "-R", p], f"→ {short(p)}")


def protected(path):
    """The home folder, anything that contains it, and the folders macOS itself keeps there."""
    real = os.path.realpath(path)
    home = os.path.realpath(HOME)
    return (home + "/").startswith(real.rstrip("/") + "/") or \
        real in {os.path.join(home, d) for d in ("Library", "Desktop", "Documents", "Downloads")} or \
        real.startswith(("/System", "/usr", "/bin", "/sbin", "/Library"))


@command("trash", "<files>", "move files to the Trash (you can put them back)", FIND, 1, 9999)
def trash(ctx, args):
    paths = expand(args)
    for p in paths:
        if protected(p):
            sys.exit(f"o: refusing to trash {p}")
    if move_to_trash(paths):
        return 1
    print("\n".join(f"trashed {short(p)}" for p in paths))
    return 0


def move_to_trash(paths):
    if os.path.exists("/usr/bin/trash"):
        cmd = ["/usr/bin/trash", *paths]
    else:
        cmd = script('repeat with p in argv\ntell application "Finder" to delete (POSIX file p as alias)\nend repeat', *paths)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(f"o: {r.stderr.strip()}", file=sys.stderr)
    return r.returncode


@command("emptytrash", "", "delete everything in the Trash for good (asks first)", FIND)
def emptytrash(ctx, args):
    if not confirm(ctx, "Permanently delete everything in the Trash? This can't be undone."):
        return 1
    return quiet(["osascript", "-e", 'tell application "Finder" to empty trash'], "Trash emptied")


@command("extract", "<archive>", "unpack zip, tar, gz, 7z, rar... into its own folder", FIND, 1, 1)
def extract(ctx, args):
    src = expand(args)[0]
    stem = re.sub(r"(\.tar)?\.[^./]+$", "", src)
    if os.path.exists(stem):
        sys.exit(f"o: {short(stem)} already exists")
    if re.search(r"(?<!\.tar)\.gz$", src):
        with open(stem, "wb") as f:
            code = subprocess.run(["gunzip", "-c", src], stdout=f).returncode
    else:
        os.mkdir(stem)
        code = subprocess.run(["tar", "-xf", src, "-C", stem]).returncode
    if code:
        if os.path.isdir(stem) and not os.listdir(stem):
            os.rmdir(stem)
        elif os.path.isfile(stem):
            os.remove(stem)
        return 1
    print(f"→ {short(stem)}")
    return 0


@command("zip", "<path>", "compress a file or folder", FIND, 1, 1)
def zip_(ctx, args):
    src = expand(args)[0]
    if os.path.exists(src + ".zip"):
        sys.exit(f"o: {short(src)}.zip already exists")
    return quiet(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", src, src + ".zip"], f"→ {short(src)}.zip")


# ---------- control the Mac ----------
@command("info", "", "this Mac at a glance", MAC, safe=True)
def info(ctx, args):
    disk = shutil.disk_usage("/System/Volumes/Data" if os.path.isdir("/System/Volumes/Data") else "/")
    boot = re.search(r"sec = (\d+)", out("sysctl", "-n", "kern.boottime"))
    up = int(time.time() - int(boot[1])) if boot else 0
    mem = int(out("sysctl", "-n", "hw.memsize") or 0)
    batt = re.search(r"(\d+%); ([^;]+)", out("pmset", "-g", "batt"))
    rows = [("macOS", out("sw_vers", "-productVersion")), ("chip", out("sysctl", "-n", "machdep.cpu.brand_string")),
            ("memory", f"{mem / 2**30:.0f} GB"), ("disk", f"{size(disk.free)} free of {size(disk.total)}"),
            ("battery", f"{batt[1]}, {batt[2]}" if batt else "none"),
            ("uptime", f"{up // 86400}d {up % 86400 // 3600}h {up % 3600 // 60}m"), ("address", local_ip() or "offline")]
    for k, v in rows:
        print(f"  {k:<9}{v}")
    return 0


@command("battery", "", "battery level", MAC, safe=True)
def battery(ctx, args):
    m = re.search(r"(\d+%); ([^;]+)(?:; ([\d:]+) remaining)?", out("pmset", "-g", "batt"))
    print(f"{m[1]}, {m[2]}" + (f", {m[3]} left" if m[3] and m[3] != "0:00" else "") if m else "no battery")
    return 0


@command("vol", "<0-100>", "set the volume", MAC, 1, 1)
def vol(ctx, args):
    if not args[0].isdigit():
        sys.exit("o: use a number: o vol 40")
    v = min(100, int(args[0]))
    return quiet(["osascript", "-e", f"set volume output volume {v}"], f"volume {v}")


@command("mute", "", "sound off", MAC)
def mute(ctx, args):
    return quiet(["osascript", "-e", "set volume output muted true"], "muted")


@command("unmute", "", "sound on", MAC)
def unmute(ctx, args):
    return quiet(["osascript", "-e", "set volume output muted false"], "sound on")


@command("dark", "", "switch between light and dark mode", MAC)
def dark(ctx, args):
    return quiet(["osascript", "-e", 'tell application "System Events" to tell appearance preferences '
                  "to set dark mode to not dark mode"], "switched appearance")


@command("wifi", "[on|off]", "Wi-Fi status, or turn it on or off", MAC, 0, 1, soft=True)
def wifi(ctx, args):
    m = re.search(r"Hardware Port: Wi-Fi\nDevice: (\S+)", out("networksetup", "-listallhardwareports"))
    if not m:
        sys.exit("o: this Mac has no Wi-Fi")
    if not args:
        print(out("networksetup", "-getairportpower", m[1]).replace(f" ({m[1]})", ""))
        return 0
    if args[0] not in ("on", "off"):
        sys.exit("o: use: o wifi on  or  o wifi off")
    return quiet(["networksetup", "-setairportpower", m[1], args[0]], f"Wi-Fi {args[0]}")


PANES = {
    "wifi": "com.apple.wifi-settings-extension", "bluetooth": "com.apple.BluetoothSettings",
    "network": "com.apple.Network-Settings.extension", "sound": "com.apple.Sound-Settings.extension",
    "display": "com.apple.Displays-Settings.extension", "battery": "com.apple.Battery-Settings.extension",
    "privacy": "com.apple.settings.PrivacySecurity.extension", "keyboard": "com.apple.Keyboard-Settings.extension",
    "trackpad": "com.apple.Trackpad-Settings.extension", "notifications": "com.apple.Notifications-Settings.extension",
    "wallpaper": "com.apple.Wallpaper-Settings.extension", "storage": "com.apple.settings.Storage",
    "update": "com.apple.Software-Update-Settings.extension", "users": "com.apple.Users-Groups-Settings.extension",
    "login": "com.apple.LoginItems-Settings.extension", "appearance": "com.apple.Appearance-Settings.extension",
    "dock": "com.apple.Desktop-Settings.extension", "focus": "com.apple.Focus-Settings.extension",
}


@command("settings", "<page>", "open a settings page: " + ", ".join(list(PANES)[:6]) + "...", MAC, 1, 1, soft=True)
def settings(ctx, args):
    best = rank(args[0], [("file", k, k) for k in PANES], {}, 1)
    if not best or best[0][1] < 55:
        sys.exit("o: pages are: " + ", ".join(PANES))
    name = best[0][0][1]
    return quiet(["open", "x-apple.systempreferences:" + PANES[name]], f"→ Settings: {name}")


@command("shot", "[area|window]", "screenshot to the Desktop", MAC, 0, 1)
def shot(ctx, args):
    flags = {"area": ["-i"], "window": ["-iW"], "": []}.get(args[0] if args else "")
    if flags is None:
        sys.exit("o: use: o shot, o shot area  or  o shot window")
    p = HOME / "Desktop" / time.strftime("o-shot-%Y-%m-%d-%H%M%S.png")
    r = subprocess.run(["screencapture", *flags, str(p)], capture_output=True, text=True)
    if not p.exists():
        print("o: no screenshot taken. " + r.stderr.strip(), file=sys.stderr)
        return 1
    print(f"→ {short(str(p))}")
    return 0


@command("awake", "[minutes|off]", "stop the Mac from sleeping", MAC, 0, 1)
def awake(ctx, args):
    st = running("awake")
    if st:
        os.kill(st["pid"], signal.SIGTERM)
        (RUN_DIR / "awake.json").unlink()
    if args == ["off"]:
        print("normal sleep is back")
        return 0
    if args and not args[0].isdigit():
        sys.exit("o: use: o awake, o awake 60  or  o awake off")
    p = background(["caffeinate", "-di", *(["-t", str(int(args[0]) * 60)] if args else [])])
    save(RUN_DIR / "awake.json", {"pid": p.pid, "started": started_at(p.pid)})
    print(f"staying awake {'for ' + args[0] + ' minutes' if args else 'until you run: o awake off'}")
    return 0


@command("lock", "", "lock the screen", MAC)
def lock(ctx, args):
    return quiet(["osascript", "-e", 'tell application "System Events" to keystroke "q" using {control down, command down}'], "locked")


@command("screenoff", "", "turn the display off", MAC)
def screenoff(ctx, args):
    return quiet(["pmset", "displaysleepnow"], "display off")


@command("sleep", "", "put the Mac to sleep", MAC)
def sleep(ctx, args):
    return quiet(["pmset", "sleepnow"], "going to sleep")


def power(name, verb, question):
    @command(name, "", f"{verb} (asks first)", MAC)
    def run(ctx, args):
        if not confirm(ctx, question):
            return 1
        return quiet(["osascript", "-e", f'tell application "System Events" to {verb}'], f"{verb}...")


power("restart", "restart", "Restart this Mac now?")
power("shutdown", "shut down", "Shut down this Mac now?")
power("logout", "log out", "Log out now?")


# ---------- processes and network ----------
def listeners():
    rows, pid, name = [], 0, ""
    for line in out("lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-Fpcn").splitlines():
        if line[0] == "p":
            pid = int(line[1:])
        elif line[0] == "c":
            name = re.sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m[1], 16)), line[1:])
        elif line[0] == "n":
            row = (int(line.rsplit(":", 1)[1]), pid, name)
            if row not in rows:
                rows.append(row)
    return sorted(rows)


@command("ports", "", "what is listening on which port", PROC, safe=True)
def ports(ctx, args):
    for port, pid, name in listeners():
        print(f"  {port:<7}{name}  (pid {pid})")
    return 0


@command("top", "", "what is using the processor and memory", PROC, safe=True)
def top(ctx, args):
    rows = []
    for line in out("ps", "-Aceo", "pid=,pcpu=,rss=,comm=").splitlines():
        pid, cpu, rss, name = line.split(None, 3)
        rows.append((float(cpu), int(rss) * 1024, name, pid))
    for title, key in (("processor", 0), ("memory", 1)):
        print(f"  most {title}")
        for r in sorted(rows, key=lambda r: r[key], reverse=True)[:7]:
            print(f"    {(f'{r[0]:.0f}%' if key == 0 else size(r[1])):>8}  {r[2]}  (pid {r[3]})")
    return 0


@command("kill", "<port|pid|name>", "stop whatever is on a port, a pid, or an exact process name (asks first)", PROC, 1, 1)
def kill(ctx, args):
    want, me = args[0], os.getpid()
    if want.lstrip(":").isdigit():
        n = int(want.lstrip(":"))
        pids = sorted({(p, name) for port, p, name in listeners() if port == n})
        if not pids and not want.startswith(":"):
            name = out("ps", "-p", str(n), "-co", "comm=")
            pids = [(n, name)] if name else []
    else:
        pids = [(int(l.split(None, 1)[0]), l.split(None, 1)[1]) for l in out("ps", "-xco", "pid=,comm=").splitlines()
                if l.split(None, 1)[1].lower() == want.lower()]
    pids = [(p, n) for p, n in pids if p not in (0, 1, me, os.getppid())]
    if not pids:
        print(f"nothing found for {want}")
        return 1
    if not confirm(ctx, "Stop " + ", ".join(f"{n} (pid {p})" for p, n in pids) + "?"):
        return 1
    bad = 0
    for p, n in pids:
        try:
            os.kill(p, signal.SIGTERM)
            print(f"asked {n} (pid {p}) to stop")
        except ProcessLookupError:
            pass
        except PermissionError:
            print(f"o: {n} (pid {p}) belongs to the system or another user", file=sys.stderr)
            bad = 1
    return bad


@command("quit", "<app>", "quit an app politely, so it can ask to save", PROC, 1, 9)
def quit_(ctx, args):
    names = {re.search(r"/([^/]+)\.app/Contents/MacOS/", l)[1] for l in out("ps", "-xo", "comm=").splitlines()
             if re.match(r"(?:/[^/]+)*?/[^/]+\.app/Contents/MacOS/[^/]+$", l) and l.count(".app/") == 1}
    best = rank(" ".join(args), [("app", n, n) for n in names], {}, 1)
    if not best or match(" ".join(args), best[0][0]) < 55:
        sys.exit(f"o: no running app matches '{' '.join(args)}'")
    name = best[0][0][1]
    return quiet(script("tell application (item 1 of argv) to quit", name), f"quit {name}")


def local_ip():
    dev = re.search(r"interface: (\S+)", out("route", "-n", "get", "default"))
    return out("ipconfig", "getifaddr", dev[1]) if dev else ""


@command("ip", "[public]", "your address on this network, or on the internet", PROC, 0, 1, safe=True)
def ip(ctx, args):
    if args == ["public"]:
        print(out("curl", "-fsS", "-m", "8", "https://api.ipify.org") or "could not reach the internet")
    else:
        print(local_ip() or "offline")
    return 0


@command("serve", "[port]", "share the current folder at localhost (this Mac only)", PROC, 0, 1)
def serve(ctx, args):
    port = args[0] if args else "8080"
    if not port.isdigit():
        sys.exit("o: use a number: o serve 8080")
    print(f"http://localhost:{port}   (Ctrl-C to stop)", flush=True)
    try:
        return subprocess.run([sys.executable, "-m", "http.server", port, "--bind", "127.0.0.1"]).returncode
    except KeyboardInterrupt:
        return 0


# ---------- everyday tools ----------
def background(cmd):
    return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)


@command("calc", "<sum>", "calculator: o calc 12*(3+4)", TOOLS, 1, 99, safe=True)
def calc_(ctx, args):
    try:
        print(calc(" ".join(args)))
        return 0
    except (ValueError, SyntaxError, ArithmeticError, TypeError, RecursionError) as e:
        sys.exit(f"o: can't calculate that ({e}).")


@command("copy", "[text]", "copy text, or whatever is piped in", TOOLS, 0, 9999)
def copy(ctx, args):
    data = " ".join(args).encode() if args else b"" if sys.stdin.isatty() else sys.stdin.buffer.read()
    if not data:
        sys.exit("o: nothing to copy. Try: o copy hello  or  ls | o copy")
    subprocess.run(["pbcopy"], input=data, check=True)
    print("copied")
    return 0


@command("paste", "", "print the clipboard", TOOLS, safe=True)
def paste(ctx, args):
    return subprocess.run(["pbpaste"]).returncode


@command("timer", "<10m> [label]", "a notification after 30s, 10m or 1h", TOOLS, 1, 99)
def timer(ctx, args):
    m = re.fullmatch(r"(\d+)([smh]?)", args[0])
    if not m:
        sys.exit("o: use: o timer 10m tea")
    secs = int(m[1]) * {"s": 1, "m": 60, "": 60, "h": 3600}[m[2]]
    label = " ".join(args[1:]) or "Time is up"
    note = script('display notification (item 1 of argv) with title "o timer" sound name "Glass"', label)
    background([sys.executable, "-c", "import subprocess,sys,time; time.sleep(int(sys.argv[1])); subprocess.run(sys.argv[2:])",
                str(secs), *note])
    print(f"timer set for {time.strftime('%H:%M:%S', time.localtime(time.time() + secs))}: {label}")
    return 0


@command("note", "<text>", "save a note in Apple Notes", TOOLS, 1, 9999)
def note(ctx, args):
    return quiet(script('tell application "Notes" to make new note with properties {name:(item 1 of argv)}',
                        " ".join(args)), "saved to Notes")


@command("remind", "<text>", "add a reminder in Apple Reminders", TOOLS, 1, 9999)
def remind(ctx, args):
    return quiet(script('tell application "Reminders" to make new reminder with properties {name:(item 1 of argv)}',
                        " ".join(args)), "added to Reminders")


@command("say", "<text>", "speak out loud", TOOLS, 1, 9999)
def say(ctx, args):
    return quiet(["say", "--", " ".join(args)], "said it")


@command("music", "play|pause|next|prev", "control Apple Music", TOOLS, 1, 1, soft=True)
def music(ctx, args):
    verb = {"play": "play", "pause": "pause", "next": "next track", "prev": "previous track"}.get(args[0])
    if not verb:
        sys.exit("o: use: o music play, pause, next or prev")
    return quiet(["osascript", "-e", f'tell application "Music" to {verb}'], f"music: {args[0]}")


def brew(*args):
    if not shutil.which("brew"):
        sys.exit("o: this uses Homebrew. Get it from https://brew.sh")
    return subprocess.run(["brew", *args]).returncode


@command("install", "<package>", "install an app or tool with Homebrew", TOOLS, 1, 99)
def install(ctx, args):
    return brew("install", *args)


@command("upgrade", "", "upgrade everything installed with Homebrew", TOOLS)
def upgrade(ctx, args):
    return brew("upgrade")
