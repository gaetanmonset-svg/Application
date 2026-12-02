"""Lancement : python run.py  (options : --host, --port, --demo)."""
import argparse
import os

from app import create_app

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Atelier — demandes & plan d'investissement")
    p.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.environ.get("PORT", "5000")))
    p.add_argument("--demo", action="store_true", help="charge des données fictives si la base est vide")
    p.add_argument("--debug", action="store_true")
    a = p.parse_args()
    app = create_app({"SEED_DEMO": True} if a.demo else None)
    print(f"→ http://{a.host}:{a.port}")
    try:
        from waitress import serve  # serveur de production si disponible
        if not a.debug:
            serve(app, host=a.host, port=a.port, threads=8)
            raise SystemExit
    except ImportError:
        pass
    app.run(host=a.host, port=a.port, debug=a.debug)
