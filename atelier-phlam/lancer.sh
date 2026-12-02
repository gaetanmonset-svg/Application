#!/usr/bin/env sh
# Lancement Linux / macOS. Première fois : crée un environnement et installe les dépendances.
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
fi
exec .venv/bin/python run.py "$@"
