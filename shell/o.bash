# justopen - bash integration. Sourced by `o setup`. Works with the bash 3.2 that ships with macOS.
[ -n "$BASH_VERSION" ] || return 0
O_HOME="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
O_CONFIG="${O_CONFIG:-$HOME/.config/o}"
case ":$PATH:" in *":$O_HOME/bin:"*) ;; *) PATH="$O_HOME/bin:$PATH" ;; esac
case $- in *i*) ;; *) return 0 ;; esac
mkdir -p "$O_CONFIG"

o() {
  local d
  case $1 in
    cd)     shift; d=$(command o _path "$@") && builtin cd -- "$d" ;;
    mkcd)   [ -n "$2" ] || { echo 'o: use it like: o mkcd <name>' >&2; return 1; }
            command mkdir -p -- "$2" && builtin cd -- "$2" ;;
    alias)  if [ -n "$2" ]; then builtin alias | command grep -i -- "$2"; else builtin alias; fi ;;
    reload) exec bash -l ;;
    *)      command o "$@" ;;
  esac
}

# Up and Down search history for what is already typed; Tab ignores upper and lower case
if [[ $- == *i* ]]; then
  for _o_key in '\e[A' '\eOA'; do bind "\"$_o_key\": history-search-backward"; done
  for _o_key in '\e[B' '\eOB'; do bind "\"$_o_key\": history-search-forward"; done
  unset _o_key
  bind 'set completion-ignore-case on'
  bind 'set show-all-if-ambiguous on'
  shopt -s histappend checkwinsize
  HISTCONTROL=${HISTCONTROL:-ignoreboth}
  [ "${HISTSIZE:-0}" -ge 10000 ] || HISTSIZE=10000
fi

_o_last_dir=$PWD
_o_visit() {
  local code=$?
  if [ "$PWD" != "$_o_last_dir" ]; then
    _o_last_dir=$PWD
    [ "$PWD" = "$HOME" ] || [ "$PWD" = / ] || printf '%s\n' "$PWD" >> "$O_CONFIG/dirs"
  fi
  return $code
}
PROMPT_COMMAND="_o_visit${PROMPT_COMMAND:+; $PROMPT_COMMAND}"

_o_complete() {
  local line cur=${COMP_WORDS[COMP_CWORD]}
  COMPREPLY=()
  while IFS= read -r line; do
    line=${line%%:*}
    case $line in "$cur"*) COMPREPLY+=("$(printf '%q' "$line")") ;; esac
  done < <(command o _complete "${COMP_WORDS[@]:1:COMP_CWORD}" 2>/dev/null)
}
complete -o default -F _o_complete o

# shellcheck source=/dev/null
if [ -f "$O_CONFIG/custom.bash" ]; then . "$O_CONFIG/custom.bash"; fi
