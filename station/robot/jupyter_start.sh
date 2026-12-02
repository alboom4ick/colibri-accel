#!/bin/bash
# Runs ON the Ned2 (Ubuntu/Pi). Usage: jupyter_start.sh install|start|stop|status
# Token comes from ~/.jupyter_token (created on first start). Listens on all interfaces, port 8888.
PORT=${JUPYTER_PORT:-8888}
case "$1" in
  install)  # needs internet on the robot (e.g. robot joined a network with internet) or a pip mirror
    python3 -m pip install --user notebook ;;
  start)
    [ -f ~/.jupyter_token ] || head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' > ~/.jupyter_token
    pgrep -f "jupyter-notebook|jupyter notebook" >/dev/null && { echo already running; exit 0; }
    mkdir -p ~/notebooks
    nohup python3 -m notebook --no-browser --ip=0.0.0.0 --port=$PORT --notebook-dir=$HOME/notebooks \
      --NotebookApp.token="$(cat ~/.jupyter_token)" > ~/jupyter.log 2>&1 &
    sleep 3; echo started ;;
  stop)   pkill -f "jupyter-notebook|jupyter notebook"; echo stopped ;;
  status) pgrep -f "jupyter-notebook|jupyter notebook" >/dev/null && echo running || echo stopped ;;
  *) echo "usage: $0 install|start|stop|status"; exit 2 ;;
esac
