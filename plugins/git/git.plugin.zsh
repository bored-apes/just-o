# short git commands: gs, ga, gcm, gp, gl, glog, gundo
alias g=git gs='git status -sb' ga='git add' gaa='git add --all' gd='git diff' gds='git diff --staged'
alias gc='git commit' gcm='git commit -m' gca='git commit --amend' gb='git branch' gsw='git switch' gswc='git switch -c'
alias gf='git fetch --prune' gl='git pull --ff-only' gp='git push' gpu='git push -u origin HEAD'
alias gst='git stash' gstp='git stash pop' grs='git restore' gcl='git clone'
alias glog='git log --oneline --graph --decorate -20'
alias gundo='git reset --soft HEAD~1'   # take back the last commit, keep the changes
groot() { cd -- "$(git rev-parse --show-toplevel)" }
