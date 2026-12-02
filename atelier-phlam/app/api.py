"""API REST JSON."""
import json
from datetime import date

from flask import Blueprint, current_app, jsonify, request, session

from . import domain
from .db import get_db, now_iso, row, rows
from .validation import CODE_RE, COLOR_RE, ValidationError, Validator

bp = Blueprint("api", __name__, url_prefix="/api")


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


@bp.app_errorhandler(ApiError)
def _api_error(e):
    return jsonify({"error": e.message}), e.status


@bp.app_errorhandler(ValidationError)
def _validation_error(e):
    return jsonify({"error": e.message, "fields": e.fields}), 400


def body():
    data = request.get_json(silent=True)
    if data is None:
        raise ApiError("Corps JSON attendu", 400)
    return data


# ---------------------------------------------------------------------------
# Paramètres (config fichier + surcharges enregistrées en base)
# ---------------------------------------------------------------------------

EDITABLE_SETTINGS = {
    "hourly_rate": (0, 10000),
    "vat_rate": (0, 100),
    "plan_years_ahead": (1, 15),
}


def get_settings():
    s = dict(current_app.config["INSTANCE"]["settings"])
    r = row(get_db().execute("SELECT value FROM meta WHERE key='settings'"))
    if r and r["value"]:
        try:
            s.update(json.loads(r["value"]))
        except ValueError:
            pass
    s.setdefault("amount_basis", "TTC")
    return s


def ref_map(kind, active_only=False):
    q = "SELECT * FROM ref_items WHERE kind=?" + (" AND active=1" if active_only else "") + " ORDER BY sort, label"
    return {r["code"]: r for r in rows(get_db().execute(q, (kind,)))}


def allowed_ref(kind, current=None):
    """Codes acceptés : référentiels actifs + la valeur actuelle (même désactivée)."""
    codes = set(ref_map(kind, active_only=True))
    if current:
        codes.add(current)
    return codes


def author():
    from urllib.parse import unquote
    a = unquote(request.headers.get("X-User", "")).strip()
    return a[:100]


# ---------------------------------------------------------------------------
# Authentification optionnelle
# ---------------------------------------------------------------------------

@bp.before_request
def _auth():
    if not current_app.config.get("PASSWORD"):
        return None
    if request.endpoint in ("api.meta", "api.login", "api.logout"):
        return None
    if not session.get("auth"):
        return jsonify({"error": "Authentification requise"}), 401
    return None


@bp.post("/login")
def login():
    pwd = (request.get_json(silent=True) or {}).get("password", "")
    expected = current_app.config.get("PASSWORD")
    if not expected:
        return jsonify({"ok": True})
    import hmac
    if isinstance(pwd, str) and hmac.compare_digest(pwd.encode(), expected.encode()):
        session["auth"] = True
        session.permanent = True
        return jsonify({"ok": True})
    return jsonify({"error": "Mot de passe incorrect"}), 401


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Méta / référentiels / paramètres
# ---------------------------------------------------------------------------

@bp.get("/meta")
def meta():
    inst = current_app.config["INSTANCE"]
    needs_auth = bool(current_app.config.get("PASSWORD")) and not session.get("auth")
    out = {
        "branding": inst["branding"],
        "auth_required": needs_auth,
        "today": date.today().isoformat(),
        "current_year": date.today().year,
    }
    if needs_auth:
        return jsonify(out)
    out.update({
        "settings": get_settings(),
        "enums": {
            "project_statuses": domain.as_dict(domain.PROJECT_STATUSES),
            "project_open": sorted(domain.PROJECT_OPEN),
            "request_statuses": domain.as_dict(domain.REQUEST_STATUSES),
            "request_open": sorted(domain.REQUEST_OPEN),
            "request_transitions": {k: [c for c in domain.codes(domain.REQUEST_STATUSES) if c in v]
                                    for k, v in domain.REQUEST_TRANSITIONS.items()},
            "request_kinds": domain.as_dict(domain.REQUEST_KINDS),
            "priorities": domain.as_dict(domain.PRIORITIES),
            "invest_statuses": domain.as_dict(domain.INVEST_STATUSES),
            "invest_priorities": domain.as_dict(domain.INVEST_PRIORITIES),
            "invest_committed": sorted(domain.INVEST_COMMITTED),
            "invest_planned": sorted(domain.INVEST_PLANNED),
            "ref_kinds": domain.REF_KINDS,
        },
        "refs": {k: list(ref_map(k).values()) for k in domain.REF_KINDS},
    })
    return jsonify(out)


@bp.put("/settings")
def put_settings():
    data = body()
    v = Validator(data, partial=True)
    for k, (lo, hi) in EDITABLE_SETTINGS.items():
        v.number(k, minimum=lo, maximum=hi, integer=(k == "plan_years_ahead"))
    v.choice("amount_basis", {"HT", "TTC"}, required=False)
    clean = {k: val for k, val in v.check().items() if val is not None}
    s = get_settings()
    stored = {k: s[k] for k in list(EDITABLE_SETTINGS) + ["amount_basis"] if k in s}
    stored.update(clean)
    db = get_db()
    db.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('settings', ?)", (json.dumps(stored),))
    db.commit()
    return jsonify(get_settings())


def _ref_usage(kind, code):
    db = get_db()
    col = {"team": "team_code", "service": "service_code", "funding": "funding_code", "category": "category_code"}[kind]
    n = 0
    if kind == "team":
        n += db.execute("SELECT COUNT(*) FROM projects WHERE team_code=?", (code,)).fetchone()[0]
    if kind in ("team", "service"):
        n += db.execute(f"SELECT COUNT(*) FROM requests WHERE {col}=?", (code,)).fetchone()[0]
    n += db.execute(f"SELECT COUNT(*) FROM investments WHERE {col}=?", (code,)).fetchone()[0]
    if kind == "funding":
        n += db.execute("SELECT COUNT(*) FROM budgets WHERE funding_code=? AND amount<>0", (code,)).fetchone()[0]
    return n


@bp.post("/refs")
def create_ref():
    data = body()
    v = Validator(data)
    v.choice("kind", set(domain.REF_KINDS))
    v.text("code", required=True, max_len=20)
    v.text("label", required=True, max_len=120)
    v.text("color", max_len=7, default="#868e96")
    out = v.check()
    errs = {}
    if not CODE_RE.match(out["code"]):
        errs["code"] = "Lettres, chiffres, - et _ uniquement (20 max)"
    if not COLOR_RE.match(out["color"]):
        errs["color"] = "Couleur au format #RRGGBB"
    if errs:
        raise ValidationError(errs)
    db = get_db()
    code = out["code"].upper()
    if db.execute("SELECT 1 FROM ref_items WHERE kind=? AND code=?", (out["kind"], code)).fetchone():
        raise ValidationError({"code": "Ce code existe déjà"})
    sort = db.execute("SELECT COALESCE(MAX(sort),0)+1 FROM ref_items WHERE kind=?", (out["kind"],)).fetchone()[0]
    cur = db.execute(
        "INSERT INTO ref_items(kind, code, label, color, sort, active) VALUES (?,?,?,?,?,1)",
        (out["kind"], code, out["label"], out["color"], sort),
    )
    db.commit()
    return jsonify(row(db.execute("SELECT * FROM ref_items WHERE id=?", (cur.lastrowid,)))), 201


@bp.put("/refs/<int:rid>")
def update_ref(rid):
    db = get_db()
    cur = row(db.execute("SELECT * FROM ref_items WHERE id=?", (rid,)))
    if not cur:
        raise ApiError("Élément introuvable", 404)
    data = body()
    v = Validator(data, partial=True)
    v.text("label", required=True, max_len=120)
    v.text("color", max_len=7)
    v.number("sort", minimum=-1000, maximum=100000, integer=True)
    if "active" in data:
        if not isinstance(data["active"], bool):
            raise ValidationError({"active": "Booléen attendu"})
        v.out["active"] = 1 if data["active"] else 0
    out = v.check()
    if "color" in out and not COLOR_RE.match(out["color"] or ""):
        raise ValidationError({"color": "Couleur au format #RRGGBB"})
    if out:
        sets = ", ".join(f"{k}=?" for k in out)
        db.execute(f"UPDATE ref_items SET {sets} WHERE id=?", (*out.values(), rid))
        db.commit()
    return jsonify(row(db.execute("SELECT * FROM ref_items WHERE id=?", (rid,))))


@bp.delete("/refs/<int:rid>")
def delete_ref(rid):
    db = get_db()
    cur = row(db.execute("SELECT * FROM ref_items WHERE id=?", (rid,)))
    if not cur:
        raise ApiError("Élément introuvable", 404)
    n = _ref_usage(cur["kind"], cur["code"])
    if n:
        raise ApiError(f"Utilisé par {n} enregistrement(s) : désactivez-le plutôt que de le supprimer.", 409)
    db.execute("DELETE FROM ref_items WHERE id=?", (rid,))
    db.commit()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Projets
# ---------------------------------------------------------------------------

def project_ref_map():
    return {p["id"]: p for p in rows(get_db().execute("SELECT id, ref, title, status, team_code FROM projects"))}


def check_project_id(v, data, current=None):
    """Valide un champ project_id (identifiant existant ou vide = hors projet)."""
    if v.partial and "project_id" not in data:
        return
    pid = data.get("project_id")
    if pid in (None, ""):
        v.out["project_id"] = None
        return
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        v.errors["project_id"] = "Projet invalide"
        return
    p = row(get_db().execute("SELECT id, status FROM projects WHERE id=?", (pid,)))
    if not p:
        v.errors["project_id"] = "Projet introuvable"
    elif p["status"] not in domain.PROJECT_OPEN and pid != current:
        v.errors["project_id"] = "Ce projet est clos"
    else:
        v.out["project_id"] = pid


def project_stats(pids, settings):
    """Agrège demandes et achats par projet."""
    db = get_db()
    stats = {pid: {"requests_count": 0, "requests_open": 0, "requests_done": 0, "requests_late": 0,
                   "est_hours": 0.0, "spent_hours": 0.0, "remaining_hours": 0.0, "workshop_cost": 0.0,
                   "purchases": 0, "purchase_amount": 0.0, "purchase_committed": 0.0} for pid in pids}
    if not pids:
        return stats
    marks = ",".join("?" * len(pids))
    for r in rows(db.execute(f"SELECT * FROM requests WHERE project_id IN ({marks})", list(pids))):
        r = decorate_request(r, settings)
        s = stats[r["project_id"]]
        if r["status"] in ("refusee", "annulee"):
            continue
        s["requests_count"] += 1
        s["est_hours"] += r["est_hours"] or 0
        s["spent_hours"] += r["spent_hours"] or 0
        s["workshop_cost"] += r["cost"]
        if r["is_open"]:
            s["requests_open"] += 1
            s["remaining_hours"] += max(0.0, (r["est_hours"] or 0) - (r["spent_hours"] or 0))
            if r["is_late"]:
                s["requests_late"] += 1
        elif r["status"] == "terminee":
            s["requests_done"] += 1
    for i in rows(db.execute(f"SELECT * FROM investments WHERE project_id IN ({marks})", list(pids))):
        i = decorate_investment(i, settings)
        s = stats[i["project_id"]]
        if not i["is_planned"]:
            continue
        s["purchases"] += 1
        s["purchase_amount"] += i["amount"]
        if i["is_committed"]:
            s["purchase_committed"] += i["amount"]
    for s in stats.values():
        for k, val in s.items():
            if isinstance(val, float):
                s[k] = round(val, 2)
        s["progress"] = round(100 * s["requests_done"] / s["requests_count"]) if s["requests_count"] else 0
    return stats


def decorate_project(p, stats):
    p.update(stats.get(p["id"], {}))
    p["is_open"] = p["status"] in domain.PROJECT_OPEN
    today = date.today().isoformat()
    p["is_late"] = bool(p["is_open"] and p.get("date_target") and p["date_target"] < today)
    return p


def validate_project(data, existing=None):
    v = Validator(data, partial=existing is not None)
    v.text("title", required=True, max_len=200)
    v.text("description", max_len=10000)
    v.choice("team_code", allowed_ref("team", existing and existing["team_code"]), required=False)
    v.text("lead", max_len=120)
    v.date("date_start")
    v.date("date_target")
    out = v.check()
    start = out.get("date_start", existing and existing["date_start"])
    target = out.get("date_target", existing and existing["date_target"])
    if start and target and target < start:
        raise ValidationError({"date_target": "Antérieure à la date de début"})
    return out


def log_project(pid, typ, text):
    get_db().execute(
        "INSERT INTO project_events(project_id, at, author, type, text) VALUES (?,?,?,?,?)",
        (pid, now_iso(), author(), typ, text),
    )


def get_project_or_404(pid):
    p = row(get_db().execute("SELECT * FROM projects WHERE id=?", (pid,)))
    if not p:
        raise ApiError("Projet introuvable", 404)
    return p


def project_detail(pid):
    db = get_db()
    s = get_settings()
    p = decorate_project(get_project_or_404(pid), project_stats([pid], s))
    p["events"] = rows(db.execute("SELECT * FROM project_events WHERE project_id=? ORDER BY at, id", (pid,)))
    p["requests"] = [decorate_request(r, s) for r in rows(db.execute(
        "SELECT * FROM requests WHERE project_id=? ORDER BY CASE WHEN status IN ('terminee','refusee','annulee') "
        "THEN 1 ELSE 0 END, COALESCE(date_wanted,'9999'), id", (pid,)))]
    p["investments"] = [decorate_investment(i, s) for i in rows(db.execute(
        "SELECT * FROM investments WHERE project_id=? ORDER BY year, ref", (pid,)))]
    return p


@bp.get("/projects")
def list_projects():
    a = request.args
    q, p = ["1=1"], []
    if a.get("open") == "1":
        q.append(f"status IN ({','.join('?' * len(domain.PROJECT_OPEN))})")
        p += sorted(domain.PROJECT_OPEN)
    if a.get("status"):
        q.append("status=?")
        p.append(a["status"])
    if a.get("team"):
        q.append("team_code=?")
        p.append(a["team"])
    if a.get("q"):
        like = f"%{a['q'].strip()}%"
        q.append("(title LIKE ? OR description LIKE ? OR ref LIKE ? OR lead LIKE ?)")
        p += [like] * 4
    order = ("CASE status WHEN 'actif' THEN 0 WHEN 'preparation' THEN 1 WHEN 'en_pause' THEN 2 "
             "WHEN 'termine' THEN 3 ELSE 4 END, COALESCE(date_target,'9999'), ref")
    data = rows(get_db().execute(f"SELECT * FROM projects WHERE {' AND '.join(q)} ORDER BY {order}", p))
    stats = project_stats([d["id"] for d in data], get_settings())
    return jsonify([decorate_project(d, stats) for d in data])


@bp.post("/projects")
def create_project():
    out = validate_project(body())
    s = get_settings()
    ts = now_iso()
    year = (out.get("date_start") or date.today().isoformat())[:4]
    ref = next_ref("projects", s.get("project_prefix", "PRJ"), year)
    cur = get_db().execute(
        "INSERT INTO projects(ref, title, description, team_code, lead, status, date_start, date_target, "
        "created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (ref, out["title"], out.get("description", ""), out.get("team_code"), out.get("lead", ""),
         "preparation", out.get("date_start"), out.get("date_target"), ts, ts))
    log_project(cur.lastrowid, "created", "Projet créé")
    get_db().commit()
    return jsonify(project_detail(cur.lastrowid)), 201


@bp.get("/projects/<int:pid>")
def get_project(pid):
    return jsonify(project_detail(pid))


TRACKED_PROJ_FIELDS = {"title": "titre", "team_code": "équipe", "lead": "responsable",
                       "date_start": "date de début", "date_target": "échéance", "description": "description"}


@bp.put("/projects/<int:pid>")
def update_project(pid):
    cur = get_project_or_404(pid)
    data = body()
    if "status" in data and data["status"] != cur["status"]:
        raise ApiError("Utilisez l'action de changement de statut", 400)
    out = validate_project(data, existing=cur)
    changes = [lbl for f, lbl in TRACKED_PROJ_FIELDS.items() if f in out and out[f] != cur[f]]
    if out:
        out["updated_at"] = now_iso()
        sets = ", ".join(f"{k}=?" for k in out)
        get_db().execute(f"UPDATE projects SET {sets} WHERE id=?", (*out.values(), pid))
        if changes:
            log_project(pid, "edit", "Modifié : " + ", ".join(changes))
        get_db().commit()
    return jsonify(project_detail(pid))


@bp.post("/projects/<int:pid>/status")
def change_project_status(pid):
    cur = get_project_or_404(pid)
    data = body()
    new = data.get("status")
    labels = dict(domain.PROJECT_STATUSES)
    if new not in labels:
        raise ValidationError({"status": "Statut inconnu"})
    if new == cur["status"]:
        return jsonify(project_detail(pid))
    comment = str(data.get("comment") or "").strip()[:2000]
    if new == "abandonne" and not comment:
        raise ValidationError({"comment": "Un motif est obligatoire pour abandonner un projet"})
    date_end = date.today().isoformat() if new in ("termine", "abandonne") else None
    db = get_db()
    db.execute("UPDATE projects SET status=?, date_end=?, updated_at=? WHERE id=?", (new, date_end, now_iso(), pid))
    log_project(pid, "status", f"{labels[cur['status']]} → {labels[new]}" + (f" — {comment}" if comment else ""))
    db.commit()
    return jsonify(project_detail(pid))


@bp.post("/projects/<int:pid>/events")
def add_project_event(pid):
    get_project_or_404(pid)
    v = Validator(body())
    v.text("text", required=True, max_len=5000)
    out = v.check()
    log_project(pid, "comment", out["text"])
    get_db().commit()
    return jsonify(project_detail(pid)), 201


@bp.delete("/projects/<int:pid>")
def delete_project(pid):
    """Supprime le projet ; ses demandes et achats sont conservés (hors projet)."""
    p = get_project_or_404(pid)
    db = get_db()
    for (rid,) in db.execute("SELECT id FROM requests WHERE project_id=?", (pid,)).fetchall():
        log_request(rid, "link", f"Retirée du projet {p['ref']} (projet supprimé)")
    db.execute("UPDATE requests SET project_id=NULL WHERE project_id=?", (pid,))
    db.execute("UPDATE investments SET project_id=NULL WHERE project_id=?", (pid,))
    db.execute("DELETE FROM projects WHERE id=?", (pid,))
    db.commit()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Demandes d'atelier
# ---------------------------------------------------------------------------

def next_ref(table, prefix, year):
    pat = f"{prefix}-{year}-%"
    last = get_db().execute(
        f"SELECT ref FROM {table} WHERE ref LIKE ? ORDER BY CAST(substr(ref, ?) AS INTEGER) DESC LIMIT 1",
        (pat, len(prefix) + 7),
    ).fetchone()
    n = int(last[0].rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}-{year}-{n:04d}"


def request_cost(r, settings):
    labor = (r.get("spent_hours") or 0) * settings["hourly_rate"]
    return round(labor + (r.get("material_cost") or 0), 2)


def decorate_request(r, settings):
    r["cost"] = request_cost(r, settings)
    r["is_open"] = r["status"] in domain.REQUEST_OPEN
    today = date.today().isoformat()
    r["is_late"] = bool(r["is_open"] and r.get("date_wanted") and r["date_wanted"] < today)
    return r


def validate_request(data, existing=None):
    partial = existing is not None
    v = Validator(data, partial=partial)
    v.text("title", required=True, max_len=200)
    v.text("description", max_len=10000)
    v.choice("team_code", allowed_ref("team", existing and existing["team_code"]))
    v.text("requester", required=True, max_len=120)
    v.email("requester_email")
    v.choice("service_code", allowed_ref("service", existing and existing["service_code"]))
    v.choice("kind", set(domain.codes(domain.REQUEST_KINDS)))
    v.choice("priority", set(domain.codes(domain.PRIORITIES)), default="normale")
    v.text("assignee", max_len=120)
    v.date("date_requested")
    v.date("date_wanted")
    v.number("est_hours", maximum=100000)
    v.number("material_cost", maximum=1e9)
    if partial:
        # le temps passé se saisit normalement via le journal, mais on autorise la correction
        v.number("spent_hours", maximum=100000)
    check_project_id(v, data, existing and existing.get("project_id"))
    return v.check()


def attach_project(items):
    """Ajoute project_ref / project_title aux demandes ou achats."""
    pm = project_ref_map()
    for it in items:
        p = pm.get(it.get("project_id"))
        it["project_ref"] = p["ref"] if p else None
        it["project_title"] = p["title"] if p else None
    return items


@bp.get("/requests")
def list_requests():
    a = request.args
    q = ["1=1"]
    p = []
    if a.get("status"):
        sts = [s for s in a["status"].split(",") if s]
        q.append(f"status IN ({','.join('?' * len(sts))})")
        p += sts
    if a.get("open") == "1":
        q.append(f"status IN ({','.join('?' * len(domain.REQUEST_OPEN))})")
        p += sorted(domain.REQUEST_OPEN)
    for key, col in (("team", "team_code"), ("service", "service_code"), ("kind", "kind"), ("priority", "priority")):
        if a.get(key):
            q.append(f"{col}=?")
            p.append(a[key])
    if a.get("project"):
        if a["project"] == "_none":
            q.append("project_id IS NULL")
        else:
            q.append("project_id=?")
            p.append(a["project"])
    if a.get("q"):
        like = f"%{a['q'].strip()}%"
        q.append("(title LIKE ? OR description LIKE ? OR ref LIKE ? OR requester LIKE ? OR assignee LIKE ?)")
        p += [like] * 5
    if a.get("year"):
        q.append("substr(date_requested,1,4)=?")
        p.append(a["year"])
    order = {
        "recent": "created_at DESC, id DESC",
        "priority": "CASE priority WHEN 'urgente' THEN 0 WHEN 'haute' THEN 1 WHEN 'normale' THEN 2 ELSE 3 END, "
                    "COALESCE(date_wanted,'9999') , id",
        "wanted": "COALESCE(date_wanted,'9999'), id",
        "ref": "ref",
    }.get(a.get("sort", "recent"), "created_at DESC, id DESC")
    s = get_settings()
    data = rows(get_db().execute(f"SELECT * FROM requests WHERE {' AND '.join(q)} ORDER BY {order}", p))
    return jsonify(attach_project([decorate_request(r, s) for r in data]))


def get_request_or_404(rid):
    r = row(get_db().execute("SELECT * FROM requests WHERE id=?", (rid,)))
    if not r:
        raise ApiError("Demande introuvable", 404)
    return r


def log_request(rid, typ, text="", hours=0.0, who=None):
    get_db().execute(
        "INSERT INTO request_events(request_id, at, author, type, text, hours) VALUES (?,?,?,?,?,?)",
        (rid, now_iso(), who if who is not None else author(), typ, text, hours),
    )


@bp.post("/requests")
def create_request():
    out = validate_request(body())
    s = get_settings()
    today = date.today().isoformat()
    out["date_requested"] = out.get("date_requested") or today
    if out.get("date_wanted") and out["date_wanted"] < out["date_requested"]:
        raise ValidationError({"date_wanted": "Antérieure à la date de demande"})
    db = get_db()
    ts = now_iso()
    ref = next_ref("requests", s["request_prefix"], out["date_requested"][:4])
    cols = ["ref", "title", "description", "team_code", "requester", "requester_email", "service_code",
            "kind", "priority", "assignee", "date_requested", "date_wanted", "est_hours", "material_cost",
            "project_id", "status", "created_at", "updated_at"]
    vals = [ref, out["title"], out.get("description", ""), out["team_code"], out["requester"],
            out.get("requester_email", ""), out["service_code"], out["kind"], out["priority"],
            out.get("assignee", ""), out["date_requested"], out.get("date_wanted"),
            out.get("est_hours", 0), out.get("material_cost", 0), out.get("project_id"), "nouvelle", ts, ts]
    cur = db.execute(f"INSERT INTO requests({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", vals)
    log_request(cur.lastrowid, "created", f"Demande créée par {out['requester']}")
    if out.get("project_id"):
        log_project(out["project_id"], "link", f"Demande {ref} ajoutée : {out['title']}")
    db.commit()
    return jsonify(request_detail(cur.lastrowid)), 201


def request_detail(rid):
    db = get_db()
    r = attach_project([decorate_request(get_request_or_404(rid), get_settings())])[0]
    r["events"] = rows(db.execute("SELECT * FROM request_events WHERE request_id=? ORDER BY at, id", (rid,)))
    r["investments"] = rows(db.execute(
        "SELECT i.id, i.ref, i.title, i.year, i.status FROM investments i "
        "JOIN investment_requests l ON l.investment_id=i.id WHERE l.request_id=? ORDER BY i.year, i.ref",
        (rid,),
    ))
    return r


@bp.get("/requests/<int:rid>")
def get_request(rid):
    return jsonify(request_detail(rid))


TRACKED_REQ_FIELDS = {
    "title": "titre", "team_code": "équipe", "service_code": "service", "kind": "type",
    "priority": "priorité", "assignee": "responsable", "date_wanted": "date souhaitée",
    "est_hours": "heures estimées", "material_cost": "coût matière", "spent_hours": "heures passées",
    "project_id": "projet",
}


def log_project_move(kind, ref, title, old_pid, new_pid):
    """Trace dans les projets concernés l'arrivée / le départ d'une demande ou d'un achat."""
    if old_pid == new_pid:
        return
    if old_pid:
        log_project(old_pid, "link", f"{kind} {ref} retiré(e) du projet")
    if new_pid:
        log_project(new_pid, "link", f"{kind} {ref} ajouté(e) : {title}")


@bp.put("/requests/<int:rid>")
def update_request(rid):
    cur = get_request_or_404(rid)
    data = body()
    if "status" in data and data["status"] != cur["status"]:
        raise ApiError("Utilisez l'action de changement de statut", 400)
    out = validate_request(data, existing=cur)
    if "date_requested" in out and out["date_requested"] is None:
        out.pop("date_requested")
    merged = {**cur, **out}
    if merged.get("date_wanted") and merged["date_wanted"] < merged["date_requested"]:
        raise ValidationError({"date_wanted": "Antérieure à la date de demande"})
    changes = [lbl for f, lbl in TRACKED_REQ_FIELDS.items() if f in out and out[f] != cur[f]]
    if out:
        out["updated_at"] = now_iso()
        sets = ", ".join(f"{k}=?" for k in out)
        db = get_db()
        db.execute(f"UPDATE requests SET {sets} WHERE id=?", (*out.values(), rid))
        if changes:
            log_request(rid, "edit", "Modifié : " + ", ".join(changes))
        if "project_id" in out:
            log_project_move("Demande", cur["ref"], merged["title"], cur["project_id"], out["project_id"])
        db.commit()
    return jsonify(request_detail(rid))


@bp.post("/requests/<int:rid>/status")
def change_request_status(rid):
    cur = get_request_or_404(rid)
    data = body()
    new = data.get("status")
    labels = dict(domain.REQUEST_STATUSES)
    if new not in labels:
        raise ValidationError({"status": "Statut inconnu"})
    if new == cur["status"]:
        return jsonify(request_detail(rid))
    if new not in domain.REQUEST_TRANSITIONS[cur["status"]]:
        raise ApiError(f"Transition impossible : {labels[cur['status']]} → {labels[new]}", 409)
    comment = str(data.get("comment") or "").strip()[:2000]
    if new in ("refusee", "annulee") and not comment:
        raise ValidationError({"comment": "Un motif est obligatoire pour refuser ou annuler"})
    db = get_db()
    date_done = date.today().isoformat() if new == "terminee" else None
    db.execute("UPDATE requests SET status=?, date_done=?, updated_at=? WHERE id=?",
               (new, date_done, now_iso(), rid))
    txt = f"{labels[cur['status']]} → {labels[new]}" + (f" — {comment}" if comment else "")
    log_request(rid, "status", txt)
    db.commit()
    return jsonify(request_detail(rid))


@bp.post("/requests/<int:rid>/events")
def add_request_event(rid):
    get_request_or_404(rid)
    data = body()
    v = Validator(data)
    v.choice("type", {"comment", "time"})
    v.text("text", max_len=5000)
    v.number("hours", minimum=-1000, maximum=1000)
    out = v.check()
    if out["type"] == "comment" and not out.get("text"):
        raise ValidationError({"text": "Commentaire vide"})
    if out["type"] == "time":
        if not out.get("hours"):
            raise ValidationError({"hours": "Nombre d'heures non nul attendu"})
    db = get_db()
    if out["type"] == "time":
        spent = db.execute("SELECT spent_hours FROM requests WHERE id=?", (rid,)).fetchone()[0]
        if spent + out["hours"] < 0:
            raise ValidationError({"hours": "Le total d'heures ne peut pas devenir négatif"})
        db.execute("UPDATE requests SET spent_hours=spent_hours+?, updated_at=? WHERE id=?",
                   (out["hours"], now_iso(), rid))
    log_request(rid, out["type"], out.get("text", ""), out.get("hours", 0) if out["type"] == "time" else 0)
    db.commit()
    return jsonify(request_detail(rid)), 201


@bp.delete("/requests/<int:rid>")
def delete_request(rid):
    get_request_or_404(rid)
    db = get_db()
    db.execute("DELETE FROM requests WHERE id=?", (rid,))
    db.commit()
    return jsonify({"ok": True})


@bp.post("/requests/<int:rid>/to-investment")
def request_to_investment(rid):
    """Crée une ligne du plan d'investissement à partir d'une demande d'atelier."""
    r = get_request_or_404(rid)
    data = body()
    payload = {
        "title": data.get("title") or r["title"],
        "justification": data.get("justification")
        or f"Besoin issu de la demande atelier {r['ref']} ({r['requester']}).\n\n{r['description']}".strip(),
        "team_code": data.get("team_code", r["team_code"]),
        "service_code": data.get("service_code", r["service_code"]),
        "owner": data.get("owner", r["requester"]),
        "project_id": data.get("project_id", r["project_id"]),
        **{k: data[k] for k in ("year", "category_code", "funding_code", "quantity", "unit_price_ht",
                                "vat_rate", "priority", "supplier", "quote_ref", "expected_date") if k in data},
    }
    inv_id = _create_investment(payload)
    db = get_db()
    db.execute("INSERT OR IGNORE INTO investment_requests(investment_id, request_id) VALUES (?,?)", (inv_id, rid))
    ref = db.execute("SELECT ref FROM investments WHERE id=?", (inv_id,)).fetchone()[0]
    log_request(rid, "link", f"Ligne d'investissement {ref} créée")
    log_invest(inv_id, "link", f"Créée depuis la demande {r['ref']}")
    db.commit()
    return jsonify(investment_detail(inv_id)), 201


# ---------------------------------------------------------------------------
# Plan d'investissement
# ---------------------------------------------------------------------------

def decorate_investment(i, settings):
    ht = round(i["quantity"] * i["unit_price_ht"], 2)
    ttc = round(ht * (1 + i["vat_rate"] / 100), 2)
    i["amount_ht"] = ht
    i["amount_ttc"] = ttc
    i["amount"] = ttc if settings.get("amount_basis", "TTC") == "TTC" else ht
    i["is_committed"] = i["status"] in domain.INVEST_COMMITTED
    i["is_planned"] = i["status"] in domain.INVEST_PLANNED
    return i


def validate_investment(data, existing=None):
    partial = existing is not None
    s = get_settings()
    v = Validator(data, partial=partial)
    v.text("title", required=True, max_len=200)
    v.text("justification", max_len=10000)
    v.number("year", required=True, integer=True, minimum=2000, maximum=2100)
    v.choice("team_code", allowed_ref("team", existing and existing["team_code"]), required=False)
    v.choice("service_code", allowed_ref("service", existing and existing["service_code"]), required=False)
    v.choice("category_code", allowed_ref("category", existing and existing["category_code"]))
    v.choice("funding_code", allowed_ref("funding", existing and existing["funding_code"]))
    v.number("quantity", integer=True, minimum=1, maximum=100000, default=1)
    v.number("unit_price_ht", minimum=0, maximum=1e10)
    v.number("vat_rate", minimum=0, maximum=100, default=s["vat_rate"])
    v.choice("priority", set(domain.codes(domain.INVEST_PRIORITIES)), default="P2")
    v.text("owner", max_len=120)
    v.text("supplier", max_len=200)
    v.text("quote_ref", max_len=120)
    v.date("expected_date")
    check_project_id(v, data, existing and existing.get("project_id"))
    return v.check()


def log_invest(iid, typ, text):
    get_db().execute(
        "INSERT INTO investment_events(investment_id, at, author, type, text) VALUES (?,?,?,?,?)",
        (iid, now_iso(), author(), typ, text),
    )


def _create_investment(data, status="propose"):
    out = validate_investment(data)
    s = get_settings()
    ts = now_iso()
    ref = next_ref("investments", s["invest_prefix"], out["year"])
    cols = ["ref", "title", "justification", "year", "team_code", "service_code", "category_code",
            "funding_code", "quantity", "unit_price_ht", "vat_rate", "priority", "status", "owner",
            "supplier", "quote_ref", "expected_date", "project_id", "created_at", "updated_at"]
    vals = [ref, out["title"], out.get("justification", ""), out["year"], out.get("team_code"),
            out.get("service_code"), out["category_code"], out["funding_code"], out["quantity"],
            out["unit_price_ht"], out["vat_rate"], out["priority"], status, out.get("owner", ""),
            out.get("supplier", ""), out.get("quote_ref", ""), out.get("expected_date"),
            out.get("project_id"), ts, ts]
    cur = get_db().execute(
        f"INSERT INTO investments({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", vals)
    log_invest(cur.lastrowid, "created", "Ligne créée")
    if out.get("project_id"):
        log_project(out["project_id"], "link", f"Achat {ref} ajouté : {out['title']}")
    return cur.lastrowid


def get_investment_or_404(iid):
    i = row(get_db().execute("SELECT * FROM investments WHERE id=?", (iid,)))
    if not i:
        raise ApiError("Ligne d'investissement introuvable", 404)
    return i


def investment_detail(iid):
    db = get_db()
    i = attach_project([decorate_investment(get_investment_or_404(iid), get_settings())])[0]
    i["events"] = rows(db.execute("SELECT * FROM investment_events WHERE investment_id=? ORDER BY at, id", (iid,)))
    i["requests"] = rows(db.execute(
        "SELECT r.id, r.ref, r.title, r.status, r.team_code FROM requests r "
        "JOIN investment_requests l ON l.request_id=r.id WHERE l.investment_id=? ORDER BY r.ref",
        (iid,),
    ))
    return i


@bp.get("/investments")
def list_investments():
    a = request.args
    q = ["1=1"]
    p = []
    if a.get("year"):
        q.append("year=?")
        p.append(a["year"])
    if a.get("from"):
        q.append("year>=?")
        p.append(a["from"])
    if a.get("to"):
        q.append("year<=?")
        p.append(a["to"])
    if a.get("status"):
        sts = [s for s in a["status"].split(",") if s]
        q.append(f"status IN ({','.join('?' * len(sts))})")
        p += sts
    for key, col in (("team", "team_code"), ("service", "service_code"), ("funding", "funding_code"),
                     ("category", "category_code"), ("priority", "priority"), ("project", "project_id")):
        if a.get(key):
            if a[key] == "_none":
                q.append(f"{col} IS NULL")
            else:
                q.append(f"{col}=?")
                p.append(a[key])
    if a.get("q"):
        like = f"%{a['q'].strip()}%"
        q.append("(title LIKE ? OR justification LIKE ? OR ref LIKE ? OR supplier LIKE ? OR owner LIKE ?)")
        p += [like] * 5
    s = get_settings()
    data = rows(get_db().execute(
        f"SELECT * FROM investments WHERE {' AND '.join(q)} ORDER BY year, priority, ref", p))
    return jsonify(attach_project([decorate_investment(i, s) for i in data]))


@bp.post("/investments")
def create_investment():
    data = body()
    iid = _create_investment(data)
    for rid in data.get("request_ids") or []:
        if isinstance(rid, int) and get_db().execute("SELECT 1 FROM requests WHERE id=?", (rid,)).fetchone():
            get_db().execute("INSERT OR IGNORE INTO investment_requests VALUES (?,?)", (iid, rid))
    get_db().commit()
    return jsonify(investment_detail(iid)), 201


@bp.get("/investments/<int:iid>")
def get_investment(iid):
    return jsonify(investment_detail(iid))


TRACKED_INV_FIELDS = {
    "title": "intitulé", "year": "année", "team_code": "équipe", "service_code": "service",
    "category_code": "catégorie", "funding_code": "financement", "quantity": "quantité",
    "unit_price_ht": "prix unitaire", "vat_rate": "TVA", "priority": "priorité",
    "supplier": "fournisseur", "quote_ref": "devis", "expected_date": "date prévue", "owner": "porteur",
    "project_id": "projet",
}


@bp.put("/investments/<int:iid>")
def update_investment(iid):
    cur = get_investment_or_404(iid)
    data = body()
    if "status" in data and data["status"] != cur["status"]:
        raise ApiError("Utilisez l'action de changement de statut", 400)
    out = validate_investment(data, existing=cur)
    changes = []
    for f, lbl in TRACKED_INV_FIELDS.items():
        if f in out and out[f] != cur[f]:
            if f == "year":
                changes.append(f"année {cur['year']} → {out['year']}")
            else:
                changes.append(lbl)
    if out:
        out["updated_at"] = now_iso()
        sets = ", ".join(f"{k}=?" for k in out)
        db = get_db()
        db.execute(f"UPDATE investments SET {sets} WHERE id=?", (*out.values(), iid))
        if changes:
            log_invest(iid, "edit", "Modifié : " + ", ".join(changes))
        if "project_id" in out:
            log_project_move("Achat", cur["ref"], out.get("title", cur["title"]), cur["project_id"], out["project_id"])
        db.commit()
    return jsonify(investment_detail(iid))


@bp.post("/investments/<int:iid>/status")
def change_investment_status(iid):
    cur = get_investment_or_404(iid)
    data = body()
    new = data.get("status")
    labels = dict(domain.INVEST_STATUSES)
    if new not in labels:
        raise ValidationError({"status": "Statut inconnu"})
    comment = str(data.get("comment") or "").strip()[:2000]
    if new in ("refuse", "reporte") and not comment:
        raise ValidationError({"comment": "Un motif est obligatoire"})
    if new == cur["status"]:
        return jsonify(investment_detail(iid))
    db = get_db()
    db.execute("UPDATE investments SET status=?, updated_at=? WHERE id=?", (new, now_iso(), iid))
    log_invest(iid, "status", f"{labels[cur['status']]} → {labels[new]}" + (f" — {comment}" if comment else ""))
    db.commit()
    return jsonify(investment_detail(iid))


@bp.post("/investments/<int:iid>/postpone")
def postpone_investment(iid):
    """Décale une ligne d'une ou plusieurs années (reste dans le plan)."""
    cur = get_investment_or_404(iid)
    data = body()
    v = Validator(data)
    v.number("years", integer=True, minimum=1, maximum=10, default=1)
    v.text("comment", max_len=2000)
    out = v.check()
    if cur["status"] in ("commande", "livre"):
        raise ApiError("Une ligne déjà commandée ou livrée ne peut pas être reportée", 409)
    new_year = cur["year"] + out["years"]
    new_status = "propose" if cur["status"] in ("reporte", "refuse") else cur["status"]
    db = get_db()
    db.execute("UPDATE investments SET year=?, status=?, updated_at=? WHERE id=?",
               (new_year, new_status, now_iso(), iid))
    log_invest(iid, "postpone", f"Reporté de {cur['year']} à {new_year}"
               + (f" — {out['comment']}" if out.get("comment") else ""))
    db.commit()
    return jsonify(investment_detail(iid))


@bp.post("/investments/<int:iid>/duplicate")
def duplicate_investment(iid):
    cur = get_investment_or_404(iid)
    data = request.get_json(silent=True) or {}
    payload = {k: cur[k] for k in ("title", "justification", "year", "team_code", "service_code",
                                   "category_code", "funding_code", "quantity", "unit_price_ht",
                                   "vat_rate", "priority", "owner", "supplier", "quote_ref", "project_id")}
    if payload["project_id"] and not get_db().execute(
            f"SELECT 1 FROM projects WHERE id=? AND status IN ({','.join('?' * len(domain.PROJECT_OPEN))})",
            (payload["project_id"], *sorted(domain.PROJECT_OPEN))).fetchone():
        payload["project_id"] = None
    if "year" in data:
        payload["year"] = data["year"]
    # on tolère les référentiels désactivés pour une copie fidèle
    for kind, col in (("team", "team_code"), ("service", "service_code"),
                      ("category", "category_code"), ("funding", "funding_code")):
        if payload[col] and payload[col] not in ref_map(kind, active_only=True):
            payload[col] = None if kind in ("team", "service") else payload[col]
    new_id = _create_investment(payload)
    log_invest(new_id, "created", f"Copie de {cur['ref']}")
    get_db().commit()
    return jsonify(investment_detail(new_id)), 201


@bp.delete("/investments/<int:iid>")
def delete_investment(iid):
    get_investment_or_404(iid)
    db = get_db()
    db.execute("DELETE FROM investments WHERE id=?", (iid,))
    db.commit()
    return jsonify({"ok": True})


@bp.post("/investments/<int:iid>/links")
def link_request(iid):
    inv = get_investment_or_404(iid)
    data = body()
    rid = data.get("request_id")
    if not isinstance(rid, int) or isinstance(rid, bool):
        raise ValidationError({"request_id": "Identifiant de demande attendu"})
    req = get_request_or_404(rid)
    db = get_db()
    cur = db.execute("INSERT OR IGNORE INTO investment_requests VALUES (?,?)", (iid, rid))
    if cur.rowcount:
        log_invest(iid, "link", f"Liée à la demande {req['ref']}")
        log_request(rid, "link", f"Liée à l'investissement {inv['ref']}")
    db.commit()
    return jsonify(investment_detail(iid))


@bp.delete("/investments/<int:iid>/links/<int:rid>")
def unlink_request(iid, rid):
    inv = get_investment_or_404(iid)
    req = get_request_or_404(rid)
    db = get_db()
    cur = db.execute("DELETE FROM investment_requests WHERE investment_id=? AND request_id=?", (iid, rid))
    if cur.rowcount:
        log_invest(iid, "link", f"Lien retiré avec {req['ref']}")
        log_request(rid, "link", f"Lien retiré avec {inv['ref']}")
    db.commit()
    return jsonify(investment_detail(iid))


# ---------------------------------------------------------------------------
# Plan pluriannuel, enveloppes, tableau de bord
# ---------------------------------------------------------------------------

def plan_years():
    a = request.args
    s = get_settings()
    y0 = date.today().year
    try:
        start = int(a.get("from", y0))
        end = int(a.get("to", y0 + int(s["plan_years_ahead"])))
    except ValueError:
        raise ApiError("Années invalides")
    if end < start or end - start > 30:
        raise ApiError("Plage d'années invalide (30 ans maximum)")
    return list(range(start, end + 1))


@bp.get("/plan")
def plan():
    years = plan_years()
    group = request.args.get("group", "category")
    col = {"category": "category_code", "team": "team_code", "funding": "funding_code",
           "service": "service_code", "priority": "priority"}.get(group)
    if not col:
        raise ApiError("Regroupement inconnu")
    s = get_settings()
    invs = [decorate_investment(i, s) for i in rows(get_db().execute(
        "SELECT * FROM investments WHERE year BETWEEN ? AND ?", (years[0], years[-1])))]
    if group == "priority":
        refs = {c: {"code": c, "label": l, "color": col_} for (c, l), col_ in
                zip(domain.INVEST_PRIORITIES, ["#c92a2a", "#f59f00", "#868e96"])}
    else:
        refs = ref_map(group)
    table = {}

    def cell():
        return {"planned": 0.0, "committed": 0.0, "count": 0}

    for i in invs:
        if not i["is_planned"]:
            continue
        key = i[col] or "_none"
        rowd = table.setdefault(key, {str(y): cell() for y in years})
        c = rowd[str(i["year"])]
        c["planned"] += i["amount"]
        c["count"] += 1
        if i["is_committed"]:
            c["committed"] += i["amount"]
    out_rows = []
    order = list(refs) + [k for k in table if k not in refs]
    for key in order:
        if key not in table:
            continue
        ref = refs.get(key) or {"code": key, "label": "Non affecté" if key == "_none" else key, "color": "#adb5bd"}
        vals = table[key]
        out_rows.append({
            "code": key, "label": ref["label"], "color": ref["color"],
            "values": {y: {k: round(v, 2) if isinstance(v, float) else v for k, v in c.items()}
                       for y, c in vals.items()},
            "total": round(sum(c["planned"] for c in vals.values()), 2),
        })
    totals = {str(y): {"planned": 0.0, "committed": 0.0, "count": 0} for y in years}
    for r in out_rows:
        for y, c in r["values"].items():
            for k in totals[y]:
                totals[y][k] += c[k]
    for y in totals:
        totals[y]["planned"] = round(totals[y]["planned"], 2)
        totals[y]["committed"] = round(totals[y]["committed"], 2)
    # enveloppes
    bud = rows(get_db().execute("SELECT year, SUM(amount) AS amount FROM budgets WHERE year BETWEEN ? AND ? "
                                "GROUP BY year", (years[0], years[-1])))
    envelopes = {str(y): 0.0 for y in years}
    for b in bud:
        envelopes[str(b["year"])] = round(b["amount"], 2)
    return jsonify({"years": years, "group": group, "rows": out_rows, "totals": totals,
                    "envelopes": envelopes, "basis": s.get("amount_basis", "TTC")})


@bp.get("/budgets")
def list_budgets():
    years = plan_years()
    s = get_settings()
    fundings = ref_map("funding")
    db = get_db()
    bud = {(b["year"], b["funding_code"]): b["amount"] for b in rows(db.execute(
        "SELECT * FROM budgets WHERE year BETWEEN ? AND ?", (years[0], years[-1])))}
    invs = [decorate_investment(i, s) for i in rows(db.execute(
        "SELECT * FROM investments WHERE year BETWEEN ? AND ?", (years[0], years[-1])))]
    used = {}
    for i in invs:
        k = (i["year"], i["funding_code"])
        u = used.setdefault(k, {"planned": 0.0, "committed": 0.0})
        if i["is_planned"]:
            u["planned"] += i["amount"]
        if i["is_committed"]:
            u["committed"] += i["amount"]
    out = []
    codes = list(fundings) + sorted({k[1] for k in list(bud) + list(used) if k[1] not in fundings})
    for code in codes:
        f = fundings.get(code) or {"code": code, "label": code, "color": "#adb5bd", "active": 0}
        line = {"code": code, "label": f["label"], "color": f["color"], "active": f["active"], "years": {}}
        for y in years:
            env = bud.get((y, code), 0.0)
            u = used.get((y, code), {"planned": 0.0, "committed": 0.0})
            line["years"][str(y)] = {
                "envelope": round(env, 2), "planned": round(u["planned"], 2),
                "committed": round(u["committed"], 2), "remaining": round(env - u["planned"], 2),
            }
        out.append(line)
    return jsonify({"years": years, "fundings": out, "basis": s.get("amount_basis", "TTC")})


@bp.put("/budgets")
def put_budgets():
    data = body()
    items = data.get("items")
    if not isinstance(items, list) or len(items) > 2000:
        raise ValidationError({"items": "Liste attendue"})
    fundings = ref_map("funding")
    db = get_db()
    clean = []
    for n, it in enumerate(items):
        v = Validator(it if isinstance(it, dict) else {})
        v.number("year", required=True, integer=True, minimum=2000, maximum=2100)
        v.choice("funding_code", set(fundings))
        v.number("amount", minimum=0, maximum=1e11)
        try:
            clean.append(v.check())
        except ValidationError as e:
            raise ValidationError({f"items[{n}].{k}": m for k, m in e.fields.items()})
    for c in clean:
        db.execute("INSERT INTO budgets(year, funding_code, amount) VALUES (?,?,?) "
                   "ON CONFLICT(year, funding_code) DO UPDATE SET amount=excluded.amount",
                   (c["year"], c["funding_code"], c["amount"]))
    db.commit()
    return jsonify({"ok": True, "count": len(clean)})


@bp.get("/dashboard")
def dashboard():
    db = get_db()
    s = get_settings()
    today = date.today()
    y = today.year
    reqs = [decorate_request(r, s) for r in rows(db.execute("SELECT * FROM requests"))]
    open_r = [r for r in reqs if r["is_open"]]
    done_year = [r for r in reqs if r["status"] == "terminee" and (r.get("date_done") or "")[:4] == str(y)]
    lead = []
    for r in done_year:
        try:
            lead.append((date.fromisoformat(r["date_done"]) - date.fromisoformat(r["date_requested"])).days)
        except (TypeError, ValueError):
            pass
    by_status = {c: 0 for c, _ in domain.REQUEST_STATUSES}
    for r in reqs:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    load = {}
    for r in open_r:
        l_ = load.setdefault(r["service_code"], {"count": 0, "remaining_hours": 0.0})
        l_["count"] += 1
        l_["remaining_hours"] += max(0.0, (r["est_hours"] or 0) - (r["spent_hours"] or 0))
    team_year = {}
    for r in reqs:
        if (r["date_requested"] or "")[:4] != str(y):
            continue
        t = team_year.setdefault(r["team_code"], {"count": 0, "hours": 0.0, "cost": 0.0})
        t["count"] += 1
        t["hours"] += r["spent_hours"] or 0
        t["cost"] += r["cost"]
    invs = [decorate_investment(i, s) for i in rows(db.execute("SELECT * FROM investments WHERE year=?", (y,)))]
    env = db.execute("SELECT COALESCE(SUM(amount),0) FROM budgets WHERE year=?", (y,)).fetchone()[0]
    inv_by_status = {}
    for i in invs:
        inv_by_status[i["status"]] = round(inv_by_status.get(i["status"], 0) + i["amount"], 2)
    urgent = sorted(
        [r for r in open_r if r["priority"] in ("urgente", "haute") or r["is_late"]],
        key=lambda r: (0 if r["priority"] == "urgente" else 1, r.get("date_wanted") or "9999"),
    )[:8]
    attach_project(urgent)
    projs = rows(db.execute(
        f"SELECT * FROM projects WHERE status IN ({','.join('?' * len(domain.PROJECT_OPEN))})",
        sorted(domain.PROJECT_OPEN)))
    pstats = project_stats([p["id"] for p in projs], s)
    projs = [decorate_project(p, pstats) for p in projs]
    projs.sort(key=lambda p: ({"actif": 0, "preparation": 1, "en_pause": 2}.get(p["status"], 3),
                              -p["requests_late"], p.get("date_target") or "9999"))
    done_projects = db.execute("SELECT COUNT(*) FROM projects WHERE status='termine' AND substr(date_end,1,4)=?",
                               (str(y),)).fetchone()[0]
    no_project = sum(1 for r in open_r if not r.get("project_id"))
    return jsonify({
        "year": y,
        "projects": {
            "open": len(projs),
            "active": sum(1 for p in projs if p["status"] == "actif"),
            "late": sum(1 for p in projs if p["is_late"] or p["requests_late"]),
            "done_year": done_projects,
            "remaining_hours": round(sum(p["remaining_hours"] for p in projs), 1),
            "requests_without_project": no_project,
            "list": projs,
        },
        "requests": {
            "open": len(open_r),
            "new": by_status.get("nouvelle", 0),
            "late": sum(1 for r in open_r if r["is_late"]),
            "done_year": len(done_year),
            "avg_lead_days": round(sum(lead) / len(lead), 1) if lead else None,
            "by_status": by_status,
            "load_by_service": {k: {"count": v["count"], "remaining_hours": round(v["remaining_hours"], 1)}
                                for k, v in load.items()},
            "by_team_year": {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in team_year.items()},
            "attention": [{k: r[k] for k in ("id", "ref", "title", "priority", "status", "team_code",
                                              "service_code", "date_wanted", "is_late", "project_id",
                                              "project_title")} for r in urgent],
        },
        "investments": {
            "planned": round(sum(i["amount"] for i in invs if i["is_planned"]), 2),
            "committed": round(sum(i["amount"] for i in invs if i["is_committed"]), 2),
            "envelope": round(env, 2),
            "count": sum(1 for i in invs if i["is_planned"]),
            "by_status": inv_by_status,
            "basis": s.get("amount_basis", "TTC"),
        },
    })
