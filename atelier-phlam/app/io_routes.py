"""Exports CSV / JSON, import CSV du plan, sauvegarde & restauration."""
import csv
import io
import json
from datetime import date

from flask import Blueprint, Response, current_app, jsonify, request

from . import domain
from .api import (ApiError, _create_investment, attach_project, decorate_investment, decorate_request,
                  get_settings, ref_map)
from .db import SCHEMA_VERSION, get_db, now_iso, rows
from .validation import ValidationError

bp = Blueprint("io", __name__, url_prefix="/api")

# CSV « à la française » : séparateur ;, décimales avec virgule, BOM UTF-8 pour Excel
SEP = ";"


def _fr_num(n):
    if n is None:
        return ""
    if isinstance(n, float):
        return f"{n:.2f}".replace(".", ",")
    return str(n)


def _csv_response(header, lines, filename):
    buf = io.StringIO()
    buf.write("﻿")
    w = csv.writer(buf, delimiter=SEP, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    w.writerow(header)
    for line in lines:
        w.writerow(["" if v is None else v for v in line])
    return Response(buf.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def _labels(kind):
    return {c: r["label"] for c, r in ref_map(kind).items()}


@bp.get("/export/requests.csv")
def export_requests():
    s = get_settings()
    teams, services = _labels("team"), _labels("service")
    st, kinds, prio = dict(domain.REQUEST_STATUSES), dict(domain.REQUEST_KINDS), dict(domain.PRIORITIES)
    data = attach_project([decorate_request(r, s) for r in rows(get_db().execute("SELECT * FROM requests ORDER BY ref"))])
    header = ["Référence", "Projet", "Titre", "Équipe", "Demandeur", "E-mail", "Service", "Type", "Priorité", "Statut",
              "Responsable", "Date demande", "Date souhaitée", "Date fin", "Heures estimées", "Heures passées",
              "Coût matière", "Coût total", "Description"]
    lines = [[r["ref"], r["project_title"] or "", r["title"], teams.get(r["team_code"], r["team_code"]), r["requester"],
              r["requester_email"], services.get(r["service_code"], r["service_code"]),
              kinds.get(r["kind"], r["kind"]), prio.get(r["priority"], r["priority"]),
              st.get(r["status"], r["status"]), r["assignee"], r["date_requested"], r["date_wanted"],
              r["date_done"], _fr_num(float(r["est_hours"])), _fr_num(float(r["spent_hours"])),
              _fr_num(float(r["material_cost"])), _fr_num(float(r["cost"])), r["description"]] for r in data]
    return _csv_response(header, lines, f"demandes-atelier-{date.today().isoformat()}.csv")


INV_CSV_COLUMNS = [
    # (en-tête, clé)
    ("Référence", "ref"), ("Année", "year"), ("Intitulé", "title"), ("Équipe", "team_code"),
    ("Service", "service_code"), ("Catégorie", "category_code"), ("Financement", "funding_code"),
    ("Quantité", "quantity"), ("Prix unitaire HT", "unit_price_ht"), ("TVA %", "vat_rate"),
    ("Montant HT", "amount_ht"), ("Montant TTC", "amount_ttc"), ("Priorité", "priority"),
    ("Statut", "status"), ("Porteur", "owner"), ("Fournisseur", "supplier"), ("Devis", "quote_ref"),
    ("Date prévue", "expected_date"), ("Justification", "justification"),
]


@bp.get("/export/investments.csv")
def export_investments():
    s = get_settings()
    a = request.args
    q, p = "SELECT * FROM investments", []
    if a.get("from") and a.get("to"):
        q += " WHERE year BETWEEN ? AND ?"
        p = [a["from"], a["to"]]
    data = [decorate_investment(i, s) for i in rows(get_db().execute(q + " ORDER BY year, priority, ref", p))]
    st = dict(domain.INVEST_STATUSES)
    lbl = {k: _labels(k) for k in domain.REF_KINDS}
    keymap = {"team_code": "team", "service_code": "service", "category_code": "category", "funding_code": "funding"}
    lines = []
    for i in data:
        line = []
        for _, key in INV_CSV_COLUMNS:
            v = i.get(key)
            if key in keymap:
                v = lbl[keymap[key]].get(v, v) if v else ""
            elif key == "status":
                v = st.get(v, v)
            elif isinstance(v, float):
                v = _fr_num(v)
            line.append(v)
        lines.append(line)
    return _csv_response([h for h, _ in INV_CSV_COLUMNS], lines, f"plan-investissement-{date.today().isoformat()}.csv")


def _norm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.replace("_", " ").split())


def _resolve_ref(kind, value):
    """Accepte le code OU le libellé (insensible à la casse/accents)."""
    if value in (None, ""):
        return None
    refs = ref_map(kind)
    v = _norm(value)
    for code, r in refs.items():
        if _norm(code) == v or _norm(r["label"]) == v:
            return code
    return "__invalid__:" + str(value)


def _resolve_choice(pairs, value, default):
    if value in (None, ""):
        return default
    v = _norm(value)
    for code, label in pairs:
        if _norm(code) == v or _norm(label) == v or _norm(label).startswith(v + " "):
            return code
    return "__invalid__:" + str(value)


@bp.post("/import/investments")
def import_investments():
    """Import CSV d'un plan (format de l'export, ou tableur simplifié).

    Colonnes reconnues (en-têtes souples) : Année, Intitulé, Équipe, Service, Catégorie,
    Financement, Quantité, Prix unitaire HT (ou Montant HT), TVA %, Priorité, Statut,
    Porteur, Fournisseur, Devis, Date prévue, Justification. La colonne Référence est ignorée
    (de nouvelles références sont attribuées).
    ?dry_run=1 : valide sans rien écrire.
    """
    f = request.files.get("file")
    if not f:
        raise ApiError("Fichier CSV manquant (champ « file »)")
    raw = f.read(current_app.config["MAX_IMPORT_BYTES"] + 1)
    if len(raw) > current_app.config["MAX_IMPORT_BYTES"]:
        raise ApiError("Fichier trop volumineux (5 Mo max)", 413)
    text = None
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    first = text.splitlines()[0] if text.strip() else ""
    delim = ";" if first.count(";") >= first.count(",") else ","
    if first.count("\t") > max(first.count(";"), first.count(",")):
        delim = "\t"
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    try:
        header = next(reader)
    except StopIteration:
        raise ApiError("Fichier vide")
    aliases = {
        "annee": "year", "year": "year", "exercice": "year",
        "intitule": "title", "titre": "title", "equipement": "title", "designation": "title",
        "equipe": "team_code", "service": "service_code", "atelier": "service_code",
        "categorie": "category_code", "financement": "funding_code", "source de financement": "funding_code",
        "financeur": "funding_code",
        "quantite": "quantity", "qte": "quantity",
        "prix unitaire ht": "unit_price_ht", "pu ht": "unit_price_ht", "montant ht": "amount_ht",
        "montant ttc": "amount_ttc",
        "tva %": "vat_rate", "tva": "vat_rate", "taux tva": "vat_rate",
        "priorite": "priority", "statut": "status", "porteur": "owner", "responsable": "owner",
        "fournisseur": "supplier", "devis": "quote_ref", "date prevue": "expected_date",
        "justification": "justification", "commentaire": "justification",
    }
    cols = [aliases.get(_norm(h)) for h in header]
    if "year" not in cols or "title" not in cols:
        raise ApiError("Colonnes « Année » et « Intitulé » obligatoires")
    dry = request.args.get("dry_run") == "1"
    created, errors = [], []
    db = get_db()
    s = get_settings()
    prepared = []
    for lineno, values in enumerate(reader, start=2):
        if not any(v.strip() for v in values):
            continue
        rec = {c: values[i].strip() if i < len(values) else "" for i, c in enumerate(cols) if c}
        payload = {k: rec.get(k) for k in ("year", "title", "justification", "quantity", "unit_price_ht",
                                           "vat_rate", "owner", "supplier", "quote_ref", "expected_date")
                   if rec.get(k) not in (None, "")}
        line_err = {}
        for kind, key in (("team", "team_code"), ("service", "service_code"),
                          ("category", "category_code"), ("funding", "funding_code")):
            code = _resolve_ref(kind, rec.get(key))
            if code and code.startswith("__invalid__:"):
                line_err[key] = f"« {code.split(':', 1)[1]} » inconnu"
            elif code:
                payload[key] = code
        prio = _resolve_choice(domain.INVEST_PRIORITIES, rec.get("priority"), "P2")
        status = _resolve_choice(domain.INVEST_STATUSES, rec.get("status"), "propose")
        if prio.startswith("__invalid__"):
            line_err["priority"] = "Priorité inconnue"
        else:
            payload["priority"] = prio
        if status.startswith("__invalid__"):
            line_err["status"] = "Statut inconnu"
        if "unit_price_ht" not in payload:
            qty = payload.get("quantity") or "1"
            try:
                q = float(str(qty).replace(",", "."))
                if rec.get("amount_ht"):
                    payload["unit_price_ht"] = float(rec["amount_ht"].replace(" ", "").replace(" ", "")
                                                     .replace(",", ".")) / q
                elif rec.get("amount_ttc"):
                    vat = float(str(payload.get("vat_rate") or s["vat_rate"]).replace(",", "."))
                    payload["unit_price_ht"] = round(float(rec["amount_ttc"].replace(" ", "")
                                                           .replace(" ", "").replace(",", ".")) / q
                                                     / (1 + vat / 100), 2)
            except (ValueError, ZeroDivisionError):
                line_err["unit_price_ht"] = "Montant illisible"
        if line_err:
            errors.append({"line": lineno, "fields": line_err})
            continue
        prepared.append((lineno, payload, status))
    from .api import validate_investment
    for lineno, payload, _ in prepared:
        try:
            validate_investment(payload)
        except ValidationError as e:
            errors.append({"line": lineno, "fields": e.fields})
    errors.sort(key=lambda e: e["line"])
    bad_lines = {e["line"] for e in errors}
    valid = sum(1 for p in prepared if p[0] not in bad_lines)
    if dry:
        return jsonify({"dry_run": True, "valid": valid, "errors": errors, "created": []})
    if errors:
        return jsonify({"dry_run": False, "valid": valid, "errors": errors, "created": []}), 400
    if not prepared:
        raise ApiError("Aucune ligne à importer")
    try:
        for lineno, payload, status in prepared:
            created.append(_create_investment(payload, status=status))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return jsonify({"dry_run": False, "errors": [], "created": created, "count": len(created)}), 201


# --- Sauvegarde complète ----------------------------------------------------

TABLES = ["ref_items", "projects", "project_events", "requests", "request_events", "investments",
          "investment_events", "investment_requests", "budgets", "meta"]


@bp.get("/export/backup.json")
def backup():
    db = get_db()
    dump = {"format": "atelier-backup", "schema_version": SCHEMA_VERSION, "exported_at": now_iso(),
            "tables": {t: rows(db.execute(f"SELECT * FROM {t}")) for t in TABLES}}
    return Response(json.dumps(dump, ensure_ascii=False, indent=1), mimetype="application/json",
                    headers={"Content-Disposition":
                             f'attachment; filename="sauvegarde-atelier-{date.today().isoformat()}.json"'})


@bp.post("/import/backup")
def restore():
    f = request.files.get("file")
    if not f:
        raise ApiError("Fichier de sauvegarde manquant (champ « file »)")
    raw = f.read(50 * 1024 * 1024 + 1)
    try:
        dump = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        raise ApiError("Fichier JSON illisible")
    if not isinstance(dump, dict) or dump.get("format") != "atelier-backup" or not isinstance(dump.get("tables"), dict):
        raise ApiError("Ce fichier n'est pas une sauvegarde de l'application")
    if int(dump.get("schema_version", 0)) > SCHEMA_VERSION:
        raise ApiError("Sauvegarde produite par une version plus récente de l'application")
    db = get_db()
    try:
        db.execute("PRAGMA foreign_keys = OFF")
        for t in reversed(TABLES):
            db.execute(f"DELETE FROM {t}")
        for t in TABLES:
            items = dump["tables"].get(t) or []
            if not isinstance(items, list):
                raise ApiError(f"Table {t} invalide")
            valid_cols = {r[1] for r in db.execute(f"PRAGMA table_info({t})")}
            for it in items:
                if not isinstance(it, dict):
                    raise ApiError(f"Ligne invalide dans {t}")
                cols = [c for c in it if c in valid_cols]
                db.execute(f"INSERT INTO {t}({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                           [it[c] for c in cols])
        bad = db.execute("PRAGMA foreign_key_check").fetchall()
        if bad:
            raise ApiError("Sauvegarde incohérente (références cassées)")
        # une sauvegarde d'une version antérieure est mise au format courant
        db.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
        db.commit()
    except ApiError:
        db.rollback()
        raise
    except Exception as e:  # noqa: BLE001
        db.rollback()
        raise ApiError(f"Restauration impossible : {e}")
    finally:
        db.execute("PRAGMA foreign_keys = ON")
    return jsonify({"ok": True, "counts": {t: len(dump["tables"].get(t) or []) for t in TABLES}})
