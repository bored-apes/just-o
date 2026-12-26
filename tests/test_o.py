"""Tests run the real command in a throwaway home, with `open` and friends replaced by stubs.

Commands that delete, stop or power off are never executed here, not even to see them refuse:
they are checked with --dry-run and by testing their safety rules as plain functions.
"""
import json, os, pty, re, select, shutil, socket, subprocess, sys, tempfile, time, unittest
from collections import namedtuple
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
from justopen import cli, core, framework, system  # noqa: E402,F401
from justopen.registry import COMMANDS  # noqa: E402

STUBS = ("open", "osascript", "pmset", "networksetup", "screencapture", "brew", "mdfind", "say", "trash")
NO_ACT = ("trash", "emptytrash", "kill", "quit", "restart", "shutdown", "logout", "sleep", "screenoff", "lock", "uninstall")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Base(unittest.TestCase):
    def setUp(self):
        self.home = Path(os.path.realpath(tempfile.mkdtemp(prefix="o-test-")))
        self.addCleanup(shutil.rmtree, self.home, True)
        self.bin, self.calls = self.home / "stubs", self.home / "calls"
        self.bin.mkdir()
        for name in STUBS:
            f = self.bin / name
            f.write_text(f'#!/bin/sh\necho "{name} $*" >> "{self.calls}"\n')
            f.chmod(0o755)
        self.env = {"HOME": str(self.home), "PATH": f"{self.bin}:{ROOT}/bin:/usr/bin:/bin:/usr/sbin:/sbin",
                    "TERM": "xterm-256color", "LANG": "en_US.UTF-8", "SHELL": "/bin/zsh", "PYTHONDONTWRITEBYTECODE": "1"}
        self.config = self.home / ".config" / "o"

    def o(self, *args, ok=None, env=None):
        words = [a for a in args if a not in ("-n", "-y")]
        assert "-n" in args or not words or words[0] not in NO_ACT, f"tests must not run {words[0]}"
        r = subprocess.run([str(ROOT / "bin/o"), *args], env={**self.env, **(env or {})}, capture_output=True,
                           text=True, cwd=self.home, stdin=subprocess.DEVNULL)
        if ok is not None:
            self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout + r.stderr

    def called(self):
        return self.calls.read_text() if self.calls.exists() else ""

    def folder(self, *parts, **files):
        d = self.home.joinpath("Desktop", *parts)
        d.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (d / name.replace("__", ".")).write_text(text)
        return d

    def zsh(self, code):
        r = subprocess.run(["zsh", "-ic", code], env=self.env, capture_output=True, text=True, cwd=self.home,
                           stdin=subprocess.DEVNULL, timeout=60)
        return r.stdout, r.stderr


class Opening(Base):
    def test_apps(self):
        self.assertIn("Calculator", self.o("-n", "calculator", ok=True))
        self.assertIn("System Settings", self.o("-n", "settings", ok=True))
        self.assertIn("Disk Utility", self.o("-n", "disk", "utility", ok=True))

    def test_sites_searches_and_ports(self):
        self.o("github.com", ok=True)
        self.o("yt", "a", "b&c", ok=True)
        self.o("3000", ok=True)
        self.assertEqual(self.called().splitlines(), [
            "open https://github.com", "open https://www.youtube.com/results?search_query=a+b%26c",
            "open http://localhost:3000"])

    def test_files_and_open_in(self):
        d = self.folder("myproj", notes__txt="x")
        self.o("myproj", ok=True)
        self.o("notes.txt", "in", "textedit", ok=True)
        self.assertIn(f"open {d}\n", self.called())
        self.assertRegex(self.called(), rf"open -a \S*TextEdit.app {d}/notes.txt")

    def opens(self, words, *expected):
        out = self.o("-n", *words.split(), ok=True)
        for e in expected:
            self.assertIn(e, out, words)

    def test_sites_by_name(self):
        for words, url in {"youtube": "https://www.youtube.com\n", "insta": "https://www.instagram.com",
                           "hacker news": "https://news.ycombinator.com", "yutube": "https://www.youtube.com",
                           "youtube lofi beats": "youtube.com/results?search_query=lofi+beats",
                           "google maps new york": "google.com/maps/search/new+york",
                           "gh torvalds/linux": "https://github.com/torvalds/linux\n",
                           "someone@example.com": "mailto:someone@example.com"}.items():
            self.opens(words, url)

    def test_app_and_project_in_any_order(self):
        self.folder("Work", "Edutech")
        self.folder("Work", "edu-tech-web-app", index__html="x")
        for words in ("term edutech", "edutech terminal", "edutech in terminal", "terminal with edutech", "term edutch"):
            self.opens(words, "Work/Edutech in Terminal")
        self.opens("term edutech web", "edu-tech-web-app in Terminal")
        self.opens("term .", "~ in Terminal")
        self.o("term edutech", ok=True)  # quoted
        self.assertIn(f"open -a /System/Applications/Utilities/Terminal.app {self.home}/Desktop/Work/Edutech", self.called())
        self.assertIn("nothing called 'zzqqxx'", self.o("term", "zzqqxx", ok=False))

    def test_a_file_named_like_an_app_still_opens(self):
        self.folder("terminal notes")
        self.opens("terminal notes", "Desktop/terminal notes\n")

    def test_browser_and_page(self):
        self.opens("safari youtube", "https://www.youtube.com in Safari")
        self.opens("yt lofi in safari", "search_query=lofi in Safari")
        self.opens("safari best pizza", "google.com/search?q=best+pizza in Safari")

    def test_several_at_once(self):
        self.opens("youtube, reddit, calculator", "youtube.com", "reddit.com", "Calculator")
        self.opens("yt hello, world", "search_query=hello%2C+world")

    def test_nicknames(self):
        self.opens("prefs", "System Settings")
        self.assertIn("o install vivaldi", self.o("vivaldi", ok=False))
        self.assertIn("term", self.o("apps", "terminal", ok=True))
        self.o("add", "tt", "terminal", ok=True)
        self.opens("tt", "Terminal")
        from justopen.names import NICKS
        for kind, table in NICKS.items():
            seen = [n for name, nicks in table.items() if not name.startswith(("IntelliJ", "Grok", "Devin")) for n in nicks]
            self.assertEqual(len(seen), len(set(seen)), f"two {kind}s share a nickname")

    def test_remembered_choice(self):
        d = self.folder("alpha-one")
        self.config.mkdir(parents=True)
        (self.config / "learned.json").write_text(json.dumps({"qqz": ["folder", "alpha-one", str(d)]}))
        self.opens("qqz", "alpha-one")
        self.assertIn("alpha-one", self.o("list", ok=True))
        self.o("rm", "qqz", ok=True)
        self.o("-n", "qqz", ok=False)

    def test_scripts_are_shown_not_run(self):
        d = self.folder("x", hello__command="echo hi")
        self.o("hello.command", ok=True)
        self.assertEqual(self.called(), f"open -R {d}/hello.command\n")

    def test_shortcuts(self):
        self.o("add", "npm", "https://npmjs.com/search?q={q}", ok=True)
        self.assertIn("q=left+pad", self.o("-n", "npm", "left", "pad", ok=True))
        self.o("rm", "npm", ok=True)
        self.o("rm", "so", ok=True)
        listing = self.o("list")
        self.assertNotIn("npm", listing)
        self.assertNotIn("stackoverflow", listing)
        self.o("add", "kill", "/tmp", ok=False)

    def test_damaged_settings_are_reported(self):
        self.config.mkdir(parents=True)
        (self.config / "shortcuts.json").write_text("{oops")
        self.assertIn("not valid JSON", self.o("vsc", ok=False))
        self.assertIn("damaged", self.o("doctor", ok=False))


class Safety(Base):
    def test_dry_run_never_acts(self):
        for name, c in COMMANDS.items():
            if not c.safe:
                self.assertIn("would run", self.o("-n", name, *["x"] * c.min, ok=True), name)
        self.assertEqual(self.called(), "")

    def test_a_guess_never_picks_a_command(self):
        for guess in ("shutdow", "emptytras", "restar", "logou"):
            self.assertNotIn("would run", self.o("-n", guess))

    def test_confirm(self):
        ctx = namedtuple("Ctx", "yes tty")
        with self.assertRaises(SystemExit):
            system.confirm(ctx(False, False), "?")
        self.assertTrue(system.confirm(ctx(True, False), "?"))

    def test_protected_folders(self):
        home = str(core.HOME)
        for p in ("/", "/Users", home, home + "/Documents", home + "/Library", "/System/Library", "/usr/local"):
            self.assertTrue(system.protected(p), p)
        for p in (home + "/Desktop/old.txt", home + "/Documents/a/b", "/Applications/Some.app"):
            self.assertFalse(system.protected(p), p)

    def test_text_is_passed_as_data(self):
        self.o("note", 'x" & (beep) & "', ok=True)
        self.assertTrue(self.called().rstrip().endswith('end run x" & (beep) & "'))

    def test_calc(self):
        self.assertEqual(self.o("calc", "12*(3+4)"), "84\n")
        for bad in ("9**9**9", "1/0", "abs(1)"):
            self.o("calc", bad, ok=False)


class System(Base):
    def test_zip_and_extract(self):
        d = self.folder("pack", a__txt="hello")
        self.o("zip", str(d), ok=True)
        self.o("extract", str(d) + ".zip", ok=False)  # the folder is already there
        d.rename(d.with_name("moved"))
        self.o("extract", str(d) + ".zip", ok=True)
        self.assertEqual((d / "pack" / "a.txt").read_text(), "hello")
        (self.home / "bad.zip").write_text("nope")
        self.o("extract", "bad.zip", ok=False)
        self.assertFalse((self.home / "bad").exists())

    def test_ports_sees_a_listener(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen()
            self.assertIn((s.getsockname()[1], os.getpid()), [r[:2] for r in system.listeners()])

    def test_read_only_commands(self):
        for cmd in ("info", "top", "help", "version", "changelog"):
            self.assertTrue(self.o(cmd, ok=True).strip(), cmd)


class Workspaces(Base):
    @unittest.skipUnless(shutil.which("npm"), "needs npm")
    def test_from_start_to_stop(self):
        port = free_port()
        self.folder("shop", package__json=json.dumps(
            {"scripts": {"dev": f"python3 -m http.server {port} --bind 127.0.0.1"}}))
        env = {"PATH": self.env["PATH"] + ":" + os.path.dirname(shutil.which("npm"))}
        try:
            self.o("start", "shop", ok=True, env=env)
            self.assertIn(f"open http://127.0.0.1:{port}", self.called())
            self.assertIn("already running", self.o("shop", ok=True, env=env))
        finally:
            self.assertIn("stopped shop", self.o("stop", "shop"))
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", port), 1)

    def test_crash_is_explained(self):
        self.folder("api", Makefile="serve:\n\techo boom; exit 3\n")
        self.assertIn("boom", self.o("start", "api", ok=False))
        self.assertIn("○ api", self.o("ws"))

    def test_two_matching_projects_are_not_guessed(self):
        self.folder("a", "site", package__json="{}")
        self.folder("b", "site", package__json="{}")
        self.assertIn("several projects", self.o("start", "site", ok=False))

    def test_token_in_git_remote_is_not_shown(self):
        d = self.folder("priv", package__json="{}")
        (d / ".git").mkdir()
        (d / ".git/config").write_text('[remote "origin"]\n\turl = https://user:SECRET@github.com/me/priv.git\n')
        text = self.o("-n", "start", "priv", ok=True)
        self.assertIn("https://github.com/me/priv", text)
        self.assertNotIn("SECRET", text)


class Framework(Base):
    def git(self, cwd, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, env=self.env,
                       check=True, capture_output=True)

    def test_setup_is_repeatable_and_reversible(self):
        rc = self.home / ".zshrc"
        rc.write_text("export MINE=1\n")
        self.o("setup", ok=True)
        once = rc.read_text()
        self.assertIn("already connected", self.o("setup", ok=True))
        self.assertEqual(rc.read_text(), once)
        self.assertEqual(len(list(self.home.glob(".zshrc.before-o-*"))), 1)
        framework.edit_rc(rc, "")
        self.assertEqual(rc.read_text().strip(), "export MINE=1")

    def test_block_from_when_it_was_called_just_o(self):
        rc = self.home / ".zshrc"
        rc.write_text("mine=1\n# >>> just-o >>>\nif [ -r /old ]; then source /old; fi\n# <<< just-o <<<\nmore=2\n")
        self.o("setup", "zsh", ok=True)
        text = rc.read_text()
        self.assertNotIn(">>> just-o", text)
        self.assertEqual(text.count(">>> justopen >>>"), 1)
        self.assertTrue("mine=1" in text and "more=2" in text)

    def test_fresh_shell(self):
        self.o("setup", ok=True)
        out, err = self.zsh('whence -w o gs; print -r -- "$PROMPT"; print "${functions[compdef]:+comp}"')
        self.assertEqual(err.strip(), "")
        for want in ("o: alias", "gs: alias", "❯", "comp"):
            self.assertIn(want, out)

    def test_all_plugins_and_themes_load_cleanly(self):
        self.o("setup", ok=True)
        self.o("plugin", "enable", *[p.name for p in (ROOT / "plugins").iterdir() if p.is_dir()], ok=True)
        for theme in (ROOT / "themes").glob("*.zsh-theme"):
            self.o("theme", "set", theme.stem, ok=True)
            out, err = self.zsh('for f in $precmd_functions; do $f; done; print -P -- "$PROMPT$RPROMPT"')
            self.assertEqual(err.strip(), "", theme.stem)
            self.assertTrue(out.strip(), theme.stem)

    def test_branch_names_are_inert_in_the_prompt(self):
        self.o("setup", ok=True)
        d = self.folder("repo")
        self.git(d, "init", "-b", "x$(echo${IFS}RAN)%n")
        (d / "new").write_text("")
        out, _ = self.zsh(f'cd {d}; _o_git; print -P -- "$PROMPT"')
        self.assertIn("x$(echo${IFS}RAN)%n", out)
        self.assertIn("*", out)

    def test_cd_jump_and_mkcd(self):
        self.o("setup", ok=True)
        d = self.folder("deep", "invoices-2024")
        out, _ = self.zsh("o cd invoices; pwd; o mkcd new; pwd; o cd nothing-like-this; pwd")
        self.assertEqual(out.split(), [str(d), str(d / "new"), str(d / "new")])
        far = self.home / "elsewhere" / "farplace"
        far.mkdir(parents=True)
        self.zsh(f"cd {far}")  # visited once, so it can be found from now on
        self.assertIn(str(far), self.zsh("o cd farpl; pwd")[0])

    def test_no_quotes_needed_in_zsh(self):
        self.o("setup", ok=True)
        (self.home / "t.zsh").write_text("o calc 2*3\no https://x.com/?q=1\n")
        out, err = self.zsh("source ./t.zsh")
        self.assertIn("6", out, err)
        self.assertIn("open https://x.com/?q=1", self.called())

    def test_on_top_of_oh_my_zsh(self):
        omz = self.home / ".oh-my-zsh"
        omz.mkdir()
        (omz / "oh-my-zsh.sh").write_text("omz() { : }\nPROMPT='theirs> '\nalias gs='their gs'\n")
        (self.home / ".zshrc").write_text(f"source {omz}/oh-my-zsh.sh\n")
        self.assertIn("keeping its theme", self.o("setup", ok=True))
        out, err = self.zsh('print -r -- "$PROMPT"; alias gs; whence -w o')
        self.assertEqual(err.strip(), "")
        for want in ("theirs>", "their gs", "o: alias"):
            self.assertIn(want, out)

    def test_plugin_from_git(self):
        src = self.home / "hello"
        src.mkdir()
        (src / "hello.plugin.zsh").write_text("hi() { print hi-there }\n")
        self.git(src, "init", "-q"); self.git(src, "add", "."); self.git(src, "commit", "-qm", "x")
        self.o("setup", ok=True)
        self.assertIn("needs a yes", self.o("plugin", "add", str(src), ok=False))
        self.o("-y", "plugin", "add", str(src), ok=True)
        self.assertIn("hi-there", self.zsh("hi")[0])
        self.o("plugin", "enable", "../../etc", ok=False)
        self.o("theme", "set", "../x", ok=False)

    def test_versions_agree(self):
        self.assertEqual(json.loads((ROOT / "package.json").read_text())["version"], framework.version())
        self.assertIn(f"## {framework.version()}\n", (ROOT / "CHANGELOG.md").read_text())

    def test_installed_by_homebrew_or_npm(self):
        ignore = shutil.ignore_patterns(".git", "__pycache__", ".installed")
        cellar = self.home / "brew/Cellar/justopen/1.0.0/libexec"
        shutil.copytree(ROOT, cellar, ignore=ignore)
        (self.home / "brew/opt").mkdir()
        (self.home / "brew/opt/justopen").symlink_to(cellar.parent)
        modules = self.home / "lib/node_modules/justopen"
        shutil.copytree(ROOT, modules, ignore=ignore)
        npm = self.bin / "npm"
        npm.write_text(f'#!/bin/sh\necho "npm $*" >> "{self.calls}"\n')
        npm.chmod(0o755)

        def run(root, *a):
            r = subprocess.run([str(root / "bin/o"), *a], env=self.env, capture_output=True, text=True)
            return r.stdout + r.stderr
        self.assertIn("(brew)", run(cellar, "version"))
        run(cellar, "setup")
        rc = (self.home / ".zshrc").read_text()
        self.assertIn("brew/opt/justopen/libexec/shell/o.zsh", rc)  # still right after an upgrade
        self.assertNotIn("Cellar", rc)
        self.assertIn("brew/opt/justopen", self.zsh("print $O_HOME")[0])
        run(cellar, "update")
        self.assertIn("brew upgrade justopen", self.called())
        self.assertIn("(npm)", run(modules, "version"))
        run(modules, "update")
        self.assertIn("npm install -g justopen@latest", self.called())

    def test_terminal_still_opens_if_o_was_deleted(self):
        (self.home / ".zshrc").write_text(f"{framework.BEGIN}\nif [ -r /gone/o.zsh ]; then source /gone/o.zsh; fi\n{framework.END}\n")
        self.assertEqual(self.zsh("print fine")[1], "")

    def test_own_command(self):
        self.o("new", "hey", ok=True)
        self.assertIn("hello from hey", self.o("hey", ok=True))
        self.o("new", "kill", ok=False)
        self.assertIn("hey", self.o("_complete", ""))

    def test_bash(self):
        self.o("setup", "bash", ok=True)
        d = self.folder("bashdir")
        r = subprocess.run(["/bin/bash", "-lic",
                            "o cd bashdir; pwd; COMP_WORDS=(o plug); COMP_CWORD=1; _o_complete; echo $COMPREPLY"],
                           env=self.env, capture_output=True, text=True, cwd=self.home, stdin=subprocess.DEVNULL)
        self.assertIn(str(d), r.stdout, r.stderr)
        self.assertIn("plugin", r.stdout)

    def test_install_and_update(self):
        origin, dest = self.home / "origin", self.home / ".justopen"
        shutil.copytree(ROOT, origin, ignore=shutil.ignore_patterns(".git", "__pycache__", ".installed"))
        self.git(origin, "init", "-q", "-b", "main")
        self.git(origin, "add", "-A"); self.git(origin, "commit", "-qm", "one")

        def install():
            return subprocess.run(["sh", str(ROOT / "tools/install.sh")], capture_output=True, text=True,
                                  env={**self.env, "O_REMOTE": f"file://{origin}"})

        def mine(*a):
            r = subprocess.run([str(dest / "bin/o"), *a], env=self.env, capture_output=True, text=True)
            return r.stdout + r.stderr
        r = install()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(str(dest), (self.home / ".zshrc").read_text())
        self.assertIn("up to date", mine("update"))
        (origin / "VERSION").write_text("9.9.9\n")
        self.git(origin, "commit", "-qam", "two")
        self.assertIn("updated", mine("update"))
        self.assertIn("9.9.9", mine("version"))
        (dest / "VERSION").write_text("edited")
        self.assertIn("local edits", mine("update"))
        self.assertIn("already", install().stdout)


class Picker(Base):
    def keys(self, *keys, args=("-n",)):
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.home)
            os.execve(str(ROOT / "bin/o"), ["o", *args], self.env)
        text = b""

        def read(secs):
            nonlocal text
            end = time.time() + secs
            while time.time() < end:
                if select.select([fd], [], [], 0.05)[0]:
                    try:
                        text += os.read(fd, 65536)
                    except OSError:
                        return
        read(1.5)
        for k in keys:
            os.write(fd, k)
            read(0.4)
        read(1)
        os.waitpid(pid, 0)
        return re.sub(rb"\x1b\[[0-9;?]*[A-Za-z]", b"", text).decode(errors="replace")

    def test_type_and_enter(self):
        self.assertIn("would open: Calculator", self.keys(b"calculator", b"\r"))

    def test_a_pick_is_remembered(self):
        far = self.home / "Library" / "qqz-plans"  # only Spotlight finds this one
        far.mkdir(parents=True)
        (self.bin / "mdfind").write_text(f'#!/bin/sh\necho "{far}"\n')
        self.assertIn("remembered: o qqz", self.keys(b"\r", args=("qqz",)))
        (self.bin / "mdfind").write_text("#!/bin/sh\n")
        self.assertIn("qqz-plans", self.o("-n", "qqz", ok=True))

    def test_escape_opens_nothing(self):
        self.assertNotIn("would", self.keys(b"calc", b"\x1b"))


class Keys(Base):
    """Real key presses in a real terminal: what people coming from Oh My Zsh expect."""
    def press(self, shell, *keys):
        self.o("setup", shell, ok=True)
        history = self.home / f".{shell}_history"  # where macOS keeps it, whatever HISTFILE says
        history.write_text("export ONE=1\nls\nexport TWO=2\npwd\n")
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.home)
            os.execve(f"/bin/{shell}", [shell, "-il"], self.env)
        text = b""

        def read(secs):
            nonlocal text
            end = time.time() + secs
            while time.time() < end:
                if select.select([fd], [], [], 0.05)[0]:
                    try:
                        text += os.read(fd, 65536)
                    except OSError:
                        return
        read(3)
        for k in (*keys, b"exit\r"):
            os.write(fd, k)
            read(0.6)
        os.close(fd)
        os.waitpid(pid, 0)
        return text.decode(errors="replace")

    def test_up_searches_history_for_what_was_typed(self):
        for shell, up in (("zsh", b"\x1bOA"), ("bash", b"\x1b[A")):
            self.assertIn("got-2", self.press(shell, b"export", up, b"\x05; echo got-$TWO\r"), shell)
            self.assertIn("got-1", self.press(shell, b"export", up, up, b"\x05; echo got-$ONE\r"), shell)

    def test_folder_shortcuts(self):
        (self.home / "projects/alpha").mkdir(parents=True)
        out = self.press("zsh", b"cd PROJ\t\r", b"alpha\r", b"/usr\r", b"2\r", b"echo in-${PWD##*/}\r", b"take a/b\r", b"echo in-${PWD##*/}\r")
        self.assertIn("in-projects", out)
        self.assertIn("in-b", out)


if __name__ == "__main__":
    unittest.main()
