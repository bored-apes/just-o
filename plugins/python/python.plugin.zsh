# py, venv (makes .venv and turns it on), pyserve
alias py=python3 pip='python3 -m pip' pyserve='python3 -m http.server --bind 127.0.0.1'
venv() { [[ -d .venv ]] || python3 -m venv .venv || return; source .venv/bin/activate }
