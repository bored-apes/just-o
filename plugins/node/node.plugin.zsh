# nr <script> runs with whichever of npm, pnpm, yarn or bun the project uses
_o_pm() {
  local d=$PWD
  while [[ -n $d && $d != / ]]; do
    [[ -f $d/pnpm-lock.yaml ]] && { print pnpm; return }
    [[ -f $d/yarn.lock ]] && { print yarn; return }
    [[ -f $d/bun.lock || -f $d/bun.lockb ]] && { print bun; return }
    [[ -f $d/package-lock.json ]] && break
    d=${d:h}
  done
  print npm
}
ni() { local pm=$(_o_pm); if (( $# )) && [[ $pm != npm ]]; then $pm add "$@"; else $pm install "$@"; fi }
nr() { $(_o_pm) run "$@" }
alias nd='nr dev' nb='nr build' nt='nr test'
