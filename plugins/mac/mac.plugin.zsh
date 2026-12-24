# finder (open here), cdf (cd to the front Finder window), ql <file>, hidden on|off, flushdns
alias finder='open .'
cdf() { local d; d=$(osascript -e 'tell application "Finder" to POSIX path of (insertion location as alias)') && cd -- "$d" }
ql() { qlmanage -p "$@" >/dev/null 2>&1 }
hidden() {
  [[ $1 == (on|off) ]] || { print 'use: hidden on|off'; return 1 }
  defaults write com.apple.finder AppleShowAllFiles -bool ${${1/on/true}/off/false} && killall Finder
}
flushdns() { sudo dscacheutil -flushcache && sudo killall -HUP mDNSResponder }
