# justopen - zsh integration. Sourced from ~/.zshrc by `o setup`.
# With Oh My Zsh loaded it only adds things on top. Without it, it sets up the whole shell.
[[ -n $ZSH_VERSION ]] || return 0

typeset -g O_HOME=${${(%):-%x}:a:h:h}   # not :A, so Homebrew's stable link stays
typeset -g O_CONFIG=${O_CONFIG:-$HOME/.config/o}
typeset -g O_CACHE=${XDG_CACHE_HOME:-$HOME/.cache}/o
zmodload zsh/datetime
autoload -Uz add-zsh-hook

typeset -g _o_companion=0
(( $+functions[omz] )) && _o_companion=1

# ---------- git status for prompts ----------
# Sets O_GIT (branch), O_GIT_DIRTY and O_GIT_SYNC. One git call per prompt.
_o_git() {
  typeset -g O_GIT= O_GIT_DIRTY= O_GIT_SYNC=
  local line ab
  local -a lines
  lines=(${(f)"$(GIT_OPTIONAL_LOCKS=0 command git status --porcelain=v2 --branch 2>/dev/null)"})
  for line in $lines; do
    case $line in
      '# branch.oid '*)  [[ -n $O_GIT ]] || O_GIT=${${line#\# branch.oid }[1,7]} ;;
      '# branch.head (detached)') ;;
      '# branch.head '*) O_GIT=${line#\# branch.head } ;;
      '# branch.ab '*)   ab=${line#\# branch.ab }
                         [[ $ab == +0\ * ]] || O_GIT_SYNC+="↑${${ab%% *}#+}"
                         [[ $ab == *\ -0 ]] || O_GIT_SYNC+="↓${ab##*-}" ;;
      '#'*) ;;
      *) O_GIT_DIRTY='*'; break ;;
    esac
  done
  O_GIT=${O_GIT//\%/%%}   # a branch name must never be read as prompt codes
}

# ---------- how long the last command took ----------
_o_preexec() { typeset -gF _o_started=$EPOCHREALTIME }
_o_precmd() {
  typeset -g O_TOOK=
  if (( ${_o_started:-0} )); then
    local -i s=$(( EPOCHREALTIME - _o_started ))
    if (( s >= 3600 )); then O_TOOK="$(( s / 3600 ))h$(( s % 3600 / 60 ))m"
    elif (( s >= 60 )); then O_TOOK="$(( s / 60 ))m$(( s % 60 ))s"
    elif (( s >= 3 )); then O_TOOK="${s}s"; fi
  fi
  _o_started=0
  _o_git
}

# Colours usable inside ${...}, where %F{red} would end the braces early: $o_fg[red] $o_bg[4]
typeset -gA o_fg o_bg
_o_load_theme() {   # $1 = theme file
  local c
  for c in black red green yellow blue magenta cyan white {0..255}; do o_fg[$c]="%F{$c}" o_bg[$c]="%K{$c}"; done
  setopt prompt_subst
  add-zsh-hook preexec _o_preexec
  add-zsh-hook precmd _o_precmd
  source "$1"
}

# `o theme preview` only needs the prompt, drawn with sample values
if [[ -n $O_PREVIEW ]]; then
  autoload -Uz colors && colors
  if [[ $O_THEME_FILE == $O_HOME/* || $O_THEME_FILE == $O_CONFIG/themes/* ]]; then
    _o_load_theme $O_THEME_FILE
    O_GIT=main O_GIT_DIRTY='*' O_GIT_SYNC='↑1' O_TOOK=4s
    PROMPT=${(e)PROMPT}
  else
    PROMPT='(Oh My Zsh themes show up after: o theme set) '
  fi
  return 0
fi

[[ -o interactive ]] || return 0
[[ -d $O_CACHE ]] || command mkdir -p $O_CACHE
[[ -d $O_CONFIG ]] || command mkdir -p $O_CONFIG
typeset -U path fpath
path=($O_HOME/bin $path)

typeset -ga _o_plugins=()
[[ -r $O_CONFIG/enabled ]] && _o_plugins=(${(f)"$(<$O_CONFIG/enabled)"})
typeset -g _o_theme=
[[ -r $O_CONFIG/theme ]] && _o_theme=$(<$O_CONFIG/theme)

# ---------- where Oh My Zsh lives, if any of its plugins or themes are used ----------
typeset -g _o_omz=
if [[ -n ${(M)_o_plugins:#omz/*} || $_o_theme == omz/* ]]; then
  for _o_f in $O_OMZ $HOME/.oh-my-zsh $O_CONFIG/vendor/ohmyzsh; do
    [[ -r $_o_f/oh-my-zsh.sh ]] && { _o_omz=$_o_f; break }
  done
fi

_o_plugin_dir() {   # prints nothing; sets REPLY
  local name=$1 root
  REPLY=
  if [[ $name == omz/* ]]; then
    name=${name#omz/}
    [[ -n $_o_omz ]] || return 1
    for root in $_o_omz/custom/plugins $_o_omz/plugins; do
      [[ -d $root/$name ]] && { REPLY=$root/$name; return 0 }
    done
  else
    for root in $O_CONFIG/plugins $O_HOME/plugins; do
      [[ -d $root/$name ]] && { REPLY=$root/$name; return 0 }
    done
  fi
  return 1
}

for _o_f in $_o_plugins; do
  _o_plugin_dir $_o_f && fpath=($REPLY $fpath)
done
fpath=($O_HOME/shell/completions $fpath)

# ---------- full shell setup, only when nothing else did it ----------
if (( ! _o_companion )); then
  HISTFILE=${HISTFILE:-$HOME/.zsh_history}
  (( HISTSIZE < 50000 )) && HISTSIZE=50000
  (( SAVEHIST < 10000 )) && SAVEHIST=10000
  setopt extended_history hist_expire_dups_first hist_ignore_dups hist_ignore_space hist_verify share_history
  setopt auto_cd auto_pushd pushd_ignore_dups pushd_minus interactive_comments complete_in_word always_to_end
  unsetopt flow_control menu_complete

  autoload -Uz colors && colors
  zmodload zsh/complist
  autoload -Uz compinit
  _o_f=$O_CACHE/zcompdump-$ZSH_VERSION
  if [[ -n $_o_f(#qN.mh-20) ]]; then compinit -C -d $_o_f; else compinit -i -d $_o_f; command touch $_o_f; fi
  zstyle ':completion:*' menu select
  zstyle ':completion:*' matcher-list 'm:{a-zA-Z-_}={A-Za-z_-}' 'r:|=*' 'l:|=* r:|=*'
  zstyle ':completion:*' group-name ''
  zstyle ':completion:*:descriptions' format '%F{8}%d%f'
  zstyle ':completion:*' use-cache yes
  zstyle ':completion:*' cache-path $O_CACHE
  export CLICOLOR=1
  export LSCOLORS=${LSCOLORS:-Gxfxcxdxbxegedabagacad}
  zstyle ':completion:*' list-colors 'di=1;36' 'ln=35' 'ex=31'

  # Up/Down search history for what is already typed; words with Ctrl/Option arrows
  bindkey -e
  autoload -Uz up-line-or-beginning-search down-line-or-beginning-search edit-command-line
  zle -N up-line-or-beginning-search; zle -N down-line-or-beginning-search; zle -N edit-command-line
  bindkey '^[[A' up-line-or-beginning-search;   bindkey '^[OA' up-line-or-beginning-search
  bindkey '^[[B' down-line-or-beginning-search; bindkey '^[OB' down-line-or-beginning-search
  bindkey '^[[H' beginning-of-line; bindkey '^[[F' end-of-line; bindkey '^[[3~' delete-char
  bindkey '^[[1;5C' forward-word;   bindkey '^[[1;5D' backward-word
  bindkey '^[[1;3C' forward-word;   bindkey '^[[1;3D' backward-word
  bindkey '^[[5~' up-line-or-history; bindkey '^[[6~' down-line-or-history   # Page Up and Page Down
  bindkey '^[[3;5~' kill-word; bindkey '^[m' copy-prev-shell-word; bindkey '^[w' kill-region
  bindkey -s '^[l' '^q ls\n'
  bindkey '^[[Z' reverse-menu-complete; bindkey ' ' magic-space; bindkey '^X^E' edit-command-line

  # pasted links get quoted by themselves
  autoload -Uz bracketed-paste-magic url-quote-magic
  zle -N bracketed-paste bracketed-paste-magic
  zle -N self-insert url-quote-magic

  alias -- -='cd -'
  alias ...=../.. ....=../../.. .....=../../../..
  alias l='ls -lah' ll='ls -lh' la='ls -lAh' md='mkdir -p' rd=rmdir
  alias grep='grep --color=auto' egrep='grep -E' fgrep='grep -F' diff='diff --color' lsa='ls -lah' _='sudo '

  # d lists the folders you were in; 1 to 9 go back to one of them
  d() { if [[ -n $1 ]]; then dirs "$@"; else dirs -v | head -n 10; fi }
  for _o_f in {1..9}; do alias $_o_f="cd -$_o_f"; done   # - because of pushd_minus
  # take makes a folder and enters it; with a link it clones or unpacks it first
  mkcd() { command mkdir -p -- "$@" && cd -- "${@[-1]}" }
  take() {
    if [[ $1 == (https|git|ssh)*.git || $1 == git@* ]]; then
      git clone -- "$1" && cd -- "${${1:t}%.git}"
    elif [[ $1 == https://*.(tar.gz|tgz|tar.bz2|tar.xz|zip) ]]; then
      local name=${${${1:t}%.(tgz|zip)}%.tar.*}
      [[ ! -e $name ]] || { print -u2 "take: $name already exists"; return 1 }
      curl -fL --create-dirs -o "$name/${1:t}" -- "$1" && cd -- "$name" && command tar -xf "${1:t}" && command rm -- "${1:t}"
    else
      mkcd "$@"
    fi
  }
  clipcopy() { cat -- "${1:-/dev/stdin}" | pbcopy }
  clippaste() { pbpaste }

  _o_title_idle() { print -Pn '\e]0;%1~\a' }
  _o_title_busy() { print -rn -- $'\e]0;'${${1%% *}//[[:cntrl:]]/}$'\a' }
  if [[ $TERM != (dumb|linux) ]]; then
    add-zsh-hook precmd _o_title_idle
    add-zsh-hook preexec _o_title_busy
  fi

  # Oh My Zsh plugins and themes lean on its helper library
  if [[ -n $_o_omz ]]; then
    ZSH=$_o_omz ZSH_CUSTOM=${ZSH_CUSTOM:-$_o_omz/custom} ZSH_CACHE_DIR=${ZSH_CACHE_DIR:-$O_CACHE/omz}
    command mkdir -p $ZSH_CACHE_DIR/completions
    fpath=($ZSH_CACHE_DIR/completions $fpath)
    for _o_f in $ZSH/lib/*.zsh(N); do [[ ${_o_f:t} == cli.zsh ]] || source $_o_f; done
  fi
fi

# ---------- the o command itself ----------
o() {
  case $1 in
    cd)     shift; local d; d=$(command o _path "$@") && builtin cd -- "$d" ;;
    mkcd)   [[ -n $2 ]] || { print -u2 'o: use it like: o mkcd <name>'; return 1 }
            command mkdir -p -- "$2" && builtin cd -- "$2" ;;
    alias)  if [[ -n $2 ]]; then builtin alias | command grep -i -- "$2"; else builtin alias; fi ;;
    reload) if [[ -o login ]]; then exec zsh -l; else exec zsh; fi ;;
    *)      command o "$@" ;;
  esac
}
alias o='noglob o'   # so  o calc 2*3  and  o https://x.com/?q=1  need no quotes

# remember visited folders, for `o cd`
_o_visit() { [[ $PWD == $HOME || $PWD == / ]] || print -r -- "$PWD" >>| $O_CONFIG/dirs }
add-zsh-hook chpwd _o_visit

(( $+functions[compdef] )) && { autoload -Uz _o; compdef _o o }

# ---------- plugins, theme, your own files ----------
_o_load_plugin() {
  if _o_plugin_dir $1; then
    [[ -r $REPLY/${1:t}.plugin.zsh ]] && source $REPLY/${1:t}.plugin.zsh
  else
    print -u2 "o: plugin '$1' is missing (o plugin disable $1)"
  fi
}
for _o_f in ${_o_plugins:#*syntax-highlighting}; do _o_load_plugin $_o_f; done

case $_o_theme in
  ''|none) ;;
  random)
    _o_f=($O_HOME/themes/*.zsh-theme(N) $O_CONFIG/themes/*.zsh-theme(N))
    _o_load_theme $_o_f[RANDOM%$#_o_f+1] ;;
  omz/*)
    for _o_f in $_o_omz/custom/themes $_o_omz/themes; do
      [[ -r $_o_f/${_o_theme#omz/}.zsh-theme ]] && { setopt prompt_subst; source $_o_f/${_o_theme#omz/}.zsh-theme; break }
    done ;;
  *)
    for _o_f in $O_CONFIG/themes $O_HOME/themes; do
      [[ -r $_o_f/$_o_theme.zsh-theme ]] && { _o_load_theme $_o_f/$_o_theme.zsh-theme; break }
    done ;;
esac

for _o_f in $O_CONFIG/custom/*.zsh(N); do source $_o_f; done
# syntax highlighting has to come last to see every other key binding
for _o_f in ${(M)_o_plugins:#*syntax-highlighting}; do _o_load_plugin $_o_f; done

# ---------- updates ----------
_o_update_check() {
  local last=0 mode=remind
  [[ -r $O_CONFIG/last_update ]] && last=$(<$O_CONFIG/last_update)
  [[ -r $O_CONFIG/update_mode ]] && mode=$(<$O_CONFIG/update_mode)
  [[ $mode != off && $last == <-> ]] || return 0
  (( last && EPOCHSECONDS - last > 14 * 86400 )) || return 0
  if [[ $mode == auto ]]; then
    ( command o update >| $O_CACHE/update.log 2>&1 & )
  else
    print "o: it's been a while. Get the latest with:  o update"
  fi
}
_o_update_check
unset _o_f
unfunction _o_update_check
