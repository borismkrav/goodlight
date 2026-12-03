#!/bin/sh
# Starts, stops, freezes and restarts the SCRATCH API (port 8001). Never touches port 8000.
# Usage (from the project root, with WORK set to the scratchpad folder):
#   api_control.sh start | stop | pause | resume | restart
# "pause" freezes the process (SIGSTOP): connections open but nothing answers, which is how a hung server looks to a browser.
# "resume" thaws it (SIGCONT). "restart" is stop then start and appends to the same log.
PORT=8001
LOG="${WORK:?set WORK to the scratchpad folder}/api.log"

listening_pid() { lsof -tiTCP:$PORT -sTCP:LISTEN; }

wait_until_answering() {
  for _ in $(seq 1 40); do
    curl -s -o /dev/null --max-time 2 "localhost:$PORT/api/people" && return 0
    sleep 0.5
  done
  echo "API did not answer within 20 s" >&2
  return 1
}

case "$1" in
  start)
    POSTGRES_USER=scratch POSTGRES_PASSWORD=scratch POSTGRES_DB=scratch POSTGRES_PORT=55432 FRONTEND_BASE_URL=http://localhost:5174 \
      nohup .venv/bin/python -m uvicorn backend.main:app --port $PORT >> "$LOG" 2>&1 &
    wait_until_answering
    ;;
  stop) pid=$(listening_pid); [ -n "$pid" ] && kill $pid; sleep 1 ;;
  pause) pid=$(listening_pid); [ -n "$pid" ] && kill -STOP $pid ;;
  resume) pid=$(listening_pid); [ -n "$pid" ] && kill -CONT $pid ;;
  restart) "$0" stop; "$0" start ;;
  *) echo "usage: $0 start|stop|pause|resume|restart" >&2; exit 2 ;;
esac
