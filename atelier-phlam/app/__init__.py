"""Application « Atelier » — demandes d'atelier & plan pluriannuel d'investissement."""
from datetime import timedelta

from flask import Flask, Response, jsonify, render_template, request

from . import db as dbmod
from .config import Settings, load_instance

__version__ = "1.1.0"


def _theme_css(branding):
    p = branding["palette"]
    spectrum = p.get("spectrum") or [p["primary"], p["accent"]]
    stops = ", ".join(spectrum)
    return (
        ":root{"
        f"--ink:{p['ink']};--primary:{p['primary']};--primary-ink:{p['primary_ink']};"
        f"--accent:{p['accent']};--bg:{p['bg']};--surface:{p['surface']};"
        f"--spectrum:linear-gradient(90deg,{stops});"
        "}\n"
    )


def create_app(overrides=None):
    settings = Settings(overrides)
    instance = load_instance(settings.INSTANCE_CONFIG)

    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.update(
        DATABASE=settings.DATABASE,
        SECRET_KEY=settings.SECRET_KEY,
        PASSWORD=settings.PASSWORD,
        INSTANCE=instance,
        MAX_IMPORT_BYTES=settings.MAX_IMPORT_BYTES,
        MAX_CONTENT_LENGTH=60 * 1024 * 1024,
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True,
        JSON_SORT_KEYS=False,
    )
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    conn = dbmod.connect(settings.DATABASE)
    try:
        dbmod.init_schema(conn)
        dbmod.seed_referentials(conn, instance)
        if settings.SEED_DEMO:
            from .demo import seed_demo
            seed_demo(conn, instance)
    finally:
        conn.close()

    app.teardown_appcontext(dbmod.close_db)

    from .api import bp as api_bp
    from .io_routes import bp as io_bp
    app.register_blueprint(api_bp)
    app.register_blueprint(io_bp)

    @app.get("/")
    def index():
        return render_template("index.html", b=instance["branding"], version=__version__)

    @app.get("/theme.css")
    def theme():
        return Response(_theme_css(instance["branding"]), mimetype="text/css",
                        headers={"Cache-Control": "no-cache"})

    @app.get("/healthz")
    def health():
        return jsonify({"ok": True, "version": __version__})

    @app.errorhandler(404)
    def not_found(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Ressource introuvable"}), 404
        return render_template("index.html", b=instance["branding"], version=__version__), 200

    @app.errorhandler(405)
    def not_allowed(e):
        return jsonify({"error": "Méthode non autorisée"}), 405

    @app.errorhandler(413)
    def too_large(e):
        return jsonify({"error": "Fichier trop volumineux"}), 413

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"error": "Erreur interne du serveur"}), 500

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'",
        )
        return resp

    return app
