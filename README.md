# justopen

[Website](https://bored-apes.github.io/justopen/) · [Changelog](CHANGELOG.md)

Type just `o` and a few letters. Your Mac does the rest.

```
o                       live picker: type to filter, arrows, Enter
o vsc                   open an app by its name, short name or initials
o vsc portfolio         open a project in that app; `o portfolio in vsc` works too
o youtube               open a website by name; about 100 are built in
o youtube lofi beats    search it
o safari gmail          open a page in a certain browser
o gmail, teams, vsc     open several things at once
o github.com            any address works     o 3000   open localhost:3000
o portfolio             open a project: editor + dev server + browser tabs
o find invoice          find a file anywhere on this Mac
o kill 3000             stop whatever is on port 3000
o cd proj               jump to a folder by part of its name
```

Small typos are fine (`o yutube`), and when you pick something from the list, o remembers it for next time.
`o apps` and `o sites` show every name you can use.

`o help` lists everything. `o -n <anything>` shows what would happen without doing it.

## Install

macOS, with zsh or bash. Pick one:

**Homebrew**

```sh
brew tap bored-apes/justopen https://github.com/bored-apes/justopen
brew install bored-apes/justopen/justopen
o setup
```

**npm**

```sh
npm install -g justopen
o setup
```

**Neither**

```sh
sh -c "$(curl -fsSL https://raw.githubusercontent.com/bored-apes/justopen/main/tools/install.sh)"
```

Then open a new terminal window and type `o`. `o setup` adds three lines to your `.zshrc` (or `.bash_profile`), after
saving a backup. `o update` updates it, whichever way you installed it.

**Already use Oh My Zsh?** o notices, keeps your theme and plugins, and only adds itself on top.

## Make it yours

| | |
|---|---|
| `o plugin list` | see plugins; `o plugin enable docker` turns one on |
| `o plugin enable omz/kubectl` | use an [Oh My Zsh](https://github.com/ohmyzsh/ohmyzsh) plugin |
| `o plugin add zsh-users/zsh-autosuggestions` | add a plugin from GitHub |
| `o theme preview` | see the themes; `o theme set neon` picks one |
| `o theme set omz/agnoster` | use an Oh My Zsh theme |
| `o add docs "https://docs.example.com/search?q={q}"` | make a search shortcut: `o docs login` |
| `o add e "sublime text"` | give an app your own short name: `o e portfolio` |
| `o start <project>` | set up a workspace; after that, just `o <project>` |
| `o new deploy` | write your own command: `o deploy` |
| `o update auto` | keep o up to date by itself |

If you use Oh My Zsh plugins without having Oh My Zsh, o downloads it once and uses it as a library.

Your files live in `~/.config/o`: extra shell settings in `custom/*.zsh`, themes in `themes/`, plugins in `plugins/`,
commands in `commands/`. Updates never touch them.

### Writing a theme

A theme is a `<name>.zsh-theme` file that sets `PROMPT`. You can use `$O_GIT` (branch), `$O_GIT_DIRTY` (`*`),
`$O_GIT_SYNC` (`↑1↓2`) and `$O_TOOK` (how long the last command took).
Inside `${...}` write colours as `$o_fg[red]` and `$o_bg[blue]`: `${O_GIT:+ $o_fg[red]$O_GIT}`.

## What it can and can't touch

- o runs as you. It never asks for your password. Only the `flushdns` helper in the `mac` plugin uses `sudo`.
- Restart, shut down, log out, stopping processes and emptying the Trash ask first. `o trash` can be undone.
- A guess never runs anything: scripts and installers are shown in Finder, and commands need their exact name.
- macOS asks for permission the first time o controls another app. To search protected folders, give your terminal
  Full Disk Access (`o settings privacy`).
- No tracking. o only goes online when you ask: opening sites, `o update` (or `o update auto`), adding plugins,
  `o install`, `o upgrade`, `o ip public`.
- Plugins are code that runs in your terminal. Add ones you trust.

## Something wrong?

`o doctor` checks the setup. `o uninstall` removes o and cleans your shell settings.

## Develop

See [CONTRIBUTING.md](CONTRIBUTING.md). No dependencies: the Python that ships with Apple's tools (3.9+) and zsh.

MIT license. Not affiliated with Oh My Zsh.
