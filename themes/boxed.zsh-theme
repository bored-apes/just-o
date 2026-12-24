# two lines joined by a frame
PROMPT='%F{8}╭─%f %B%F{green}%n%f%b %F{8}in%f %B%~%b${O_GIT:+ $o_fg[8]on%f $o_fg[yellow]$O_GIT$O_GIT_DIRTY$O_GIT_SYNC%f}${O_TOOK:+ $o_fg[8]took $O_TOOK%f}
%F{8}╰─%f%(?.%F{green}.%F{red})$%f '
