"""Chargement de la configuration d'instance.

Tout ce qui est propre à un laboratoire (nom, logo, couleurs, équipes,
services, financeurs, taux horaire...) vit dans un fichier JSON. Pour
transposer l'application ailleurs, il suffit d'en écrire un autre et de
pointer dessus avec la variable d'environnement ATELIER_CONFIG.
"""
import json
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_CONFIG = ROOT / "config" / "instance.phlam.json"

DEFAULT_BRANDING = {
    "app_name": "Atelier",
    "org_short": "LAB",
    "org_name": "Laboratoire",
    "org_parent": "",
    "tagline": "Demandes d'atelier & plans d'investissement",
    "logo_text": "LAB",
    "logo_url": None,
    "palette": {
        "ink": "#0f1b3d",
        "primary": "#1f4bb8",
        "primary_ink": "#ffffff",
        "accent": "#e8590c",
        "bg": "#f6f7fb",
        "surface": "#ffffff",
        "spectrum": ["#6d3fd1", "#1f4bb8", "#0c8599", "#2b8a3e", "#f59f00", "#e8590c", "#c92a2a"],
    },
}


def _deep_merge(base, extra):
    out = dict(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_instance(path=None):
    path = Path(path or os.environ.get("ATELIER_CONFIG") or DEFAULT_CONFIG)
    if not path.is_absolute():
        path = ROOT / path
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    data["branding"] = _deep_merge(DEFAULT_BRANDING, data.get("branding"))
    data.setdefault("settings", {})
    s = data["settings"]
    s.setdefault("hourly_rate", 50.0)
    s.setdefault("vat_rate", 20.0)
    s.setdefault("currency", "EUR")
    s.setdefault("plan_years_ahead", 4)
    s.setdefault("request_prefix", "ATL")
    s.setdefault("invest_prefix", "INV")
    data.setdefault("referentials", {})
    data["_path"] = str(path)
    return data


class Settings:
    """Paramètres d'exécution (env > défauts)."""

    def __init__(self, overrides=None):
        o = overrides or {}
        self.DATABASE = o.get("DATABASE") or os.environ.get("ATELIER_DB") or str(ROOT / "data" / "atelier.db")
        self.INSTANCE_CONFIG = o.get("INSTANCE_CONFIG") or os.environ.get("ATELIER_CONFIG")
        self.SECRET_KEY = o.get("SECRET_KEY") or os.environ.get("ATELIER_SECRET_KEY") or secrets.token_hex(32)
        # Mot de passe partagé optionnel. Vide = pas d'authentification (usage intranet / poste local).
        self.PASSWORD = o.get("PASSWORD", os.environ.get("ATELIER_PASSWORD", ""))
        self.SEED_DEMO = o.get("SEED_DEMO", os.environ.get("ATELIER_DEMO", "") in ("1", "true", "yes"))
        self.MAX_IMPORT_BYTES = 5 * 1024 * 1024
