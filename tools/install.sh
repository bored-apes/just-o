#!/bin/sh
# Installs justopen (the `o` command). Run it with:
#   sh -c "$(curl -fsSL https://raw.githubusercontent.com/bored-apes/justopen/main/tools/install.sh)"
#
# Optional settings, as environment variables:
#   O_HOME     where to install          (default ~/.justopen)
#   O_REPO     GitHub owner/name          (default bored-apes/justopen)
#   O_REMOTE   full git address           (default https://github.com/$O_REPO.git)
#   O_BRANCH   branch or tag              (default main)
#   O_NO_SETUP set to 1 to leave your terminal settings alone
set -eu

fail() { printf 'o: %s\n' "$1" >&2; exit 1; }

main() {
  O_HOME=${O_HOME:-$HOME/.justopen}
  O_REPO=${O_REPO:-bored-apes/justopen}
  O_REMOTE=${O_REMOTE:-https://github.com/$O_REPO.git}
  O_BRANCH=${O_BRANCH:-main}

  [ "$(id -u)" -ne 0 ] || fail "please run this without sudo"
  [ "$(uname -s)" = Darwin ] || fail "only macOS is supported for now"
  # git and python3 are part of Apple's developer tools
  if ! xcode-select -p >/dev/null 2>&1; then
    fail "Apple's command line tools are needed. Run  xcode-select --install  then try again"
  fi

  if [ -e "$O_HOME" ]; then
    [ -x "$O_HOME/bin/o" ] || fail "$O_HOME already exists and isn't justopen. Move it, or set O_HOME to another folder"
    echo "justopen is already in $O_HOME. To update it, run: o update"
  else
    echo "Downloading justopen..."
    git clone --quiet --depth=1 --branch "$O_BRANCH" -- "$O_REMOTE" "$O_HOME" || fail "download failed"
    [ -x "$O_HOME/bin/o" ] || fail "the download looks wrong: no bin/o in $O_HOME"
    touch "$O_HOME/.installed"
  fi

  if [ "${O_NO_SETUP:-0}" = 1 ]; then
    echo "Installed. Connect it to your terminal with: $O_HOME/bin/o setup"
  else
    "$O_HOME/bin/o" setup
  fi
}

# Everything runs from here, so a half-finished download does nothing.
main "$@"
