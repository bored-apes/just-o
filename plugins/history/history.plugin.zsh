# h <word> searches your history; hstats shows what you type most
h() { if (( $# )); then fc -li 1 | command grep -i -- "$*"; else fc -li -30; fi }
hstats() { fc -ln 1 | awk '{c[$1]++} END {for (k in c) print c[k], k}' | sort -rn | head -${1:-15} }
