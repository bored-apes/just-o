# j <name> jumps to a folder you've used before; `up 3` goes up three
j() { o cd "$@" }
up() { local n=${1:-1} p=; [[ $n == <1-> ]] || return 1; repeat $n; do p+=../; done; cd $p }
