# short docker commands: dps, dcu, dcd, dsh <container>
alias d=docker dps='docker ps' dpa='docker ps -a' di='docker images' dl='docker logs -f'
alias dcu='docker compose up -d' dcd='docker compose down' dcl='docker compose logs -f' dcb='docker compose build'
dsh() { docker exec -it "${1:?which container?}" sh -c 'command -v bash >/dev/null && exec bash || exec sh' }
