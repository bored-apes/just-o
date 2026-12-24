# folder, branch, then a prompt that turns red after an error
PROMPT='%B%F{cyan}%~%f%b${O_GIT:+ $o_fg[magenta]$O_GIT$o_fg[yellow]$O_GIT_DIRTY$O_GIT_SYNC%f}${O_TOOK:+ $o_fg[8]$O_TOOK%f}
%(?.%F{green}.%F{red})❯%f '
