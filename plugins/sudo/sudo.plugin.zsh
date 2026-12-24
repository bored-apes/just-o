# press Esc twice to put sudo in front of the command
_o_sudo() {
  [[ -z $BUFFER ]] && zle up-history
  if [[ $BUFFER == sudo\ * ]]; then BUFFER=${BUFFER#sudo }; else BUFFER="sudo $BUFFER"; fi
  zle end-of-line
}
zle -N _o_sudo
bindkey '\e\e' _o_sudo
