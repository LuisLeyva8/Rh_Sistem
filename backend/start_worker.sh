#!/bin/sh
# arq no reintenta si Redis tira ConnectionResetError a mitad del polling loop:
# la excepción sale de main() y mata el proceso completo (ver arq/worker.py,
# _poll_iteration sin try/except para errores de conexión). Este loop evita
# que eso cuente como crash-loop para Railway: el contenedor sigue vivo
# (PID 1 = este script), solo se relanza el proceso arq internamente.
set -u

while true; do
  arq app.worker.main.WorkerSettings
  code=$?
  echo "worker exited with code $code, restarting in 2s..." >&2
  sleep 2
done
