import io
import json
from datetime import date, timedelta

from conftest import new_investment, new_request

from app import create_app

Y = date.today().year


# --- méta & référentiels -----------------------------------------------------

def test_meta_contains_branding_refs_and_enums(client):
    m = client.get("/api/meta").get_json()
    assert m["branding"]["org_short"] == "PhLAM"
    assert {r["code"] for r in m["refs"]["team"]} >= {"SQ", "DYSCO", "PHOT", "PCMT", "PMI"}
    assert m["enums"]["request_statuses"][0]["code"] == "nouvelle"
    assert m["settings"]["amount_basis"] == "TTC"


def test_theme_css_uses_palette(client):
    css = client.get("/theme.css").get_data(as_text=True)
    assert "--primary:#1747c9" in css and "linear-gradient" in css


def test_index_and_spa_fallback(client):
    assert client.get("/").status_code == 200
    assert client.get("/demandes/12").status_code == 200  # route front
    r = client.get("/api/nexiste-pas")
    assert r.status_code == 404 and r.get_json()["error"]


def test_ref_crud_and_protection(client):
    r = client.post("/api/refs", json={"kind": "team", "code": "new", "label": "Nouvelle", "color": "#123456"})
    assert r.status_code == 201 and r.get_json()["code"] == "NEW"
    rid = r.get_json()["id"]
    assert client.post("/api/refs", json={"kind": "team", "code": "NEW", "label": "x"}).status_code == 400
    assert client.post("/api/refs", json={"kind": "team", "code": "a b", "label": "x"}).status_code == 400
    assert client.post("/api/refs", json={"kind": "team", "code": "OK", "label": "x", "color": "red"}).status_code == 400
    assert client.post("/api/refs", json={"kind": "zzz", "code": "OK", "label": "x"}).status_code == 400
    # utilisé -> suppression refusée, désactivation possible
    assert new_request(client, team_code="NEW").status_code == 201
    assert client.delete(f"/api/refs/{rid}").status_code == 409
    r = client.put(f"/api/refs/{rid}", json={"active": False, "label": "Ancienne"})
    assert r.get_json()["active"] == 0
    # inactif : refusé pour une nouvelle demande...
    assert new_request(client, team_code="NEW").status_code == 400
    # ... mais une demande existante peut toujours être modifiée
    rq = client.get("/api/requests").get_json()[0]
    assert client.put(f"/api/requests/{rq['id']}", json={"title": "ok", "team_code": "NEW"}).status_code == 200
    # inutilisé -> suppression OK
    r2 = client.post("/api/refs", json={"kind": "funding", "code": "TMP", "label": "Tmp"}).get_json()
    assert client.delete(f"/api/refs/{r2['id']}").status_code == 200
    assert client.delete("/api/refs/99999").status_code == 404
    assert client.put(f"/api/refs/{rid}", json={"color": "zz"}).status_code == 400


def test_settings_update(client):
    r = client.put("/api/settings", json={"hourly_rate": 62.5, "amount_basis": "HT"})
    assert r.status_code == 200 and r.get_json()["hourly_rate"] == 62.5
    assert client.get("/api/meta").get_json()["settings"]["amount_basis"] == "HT"
    assert client.put("/api/settings", json={"hourly_rate": -1}).status_code == 400
    assert client.put("/api/settings", json={"amount_basis": "XX"}).status_code == 400
    assert client.put("/api/settings", data="pas du json", content_type="application/json").status_code == 400


# --- demandes ----------------------------------------------------------------

def test_request_create_validation(client):
    r = client.post("/api/requests", json={})
    assert r.status_code == 400
    f = r.get_json()["fields"]
    assert {"title", "team_code", "requester", "service_code", "kind"} <= set(f)
    assert new_request(client, requester_email="pas-un-mail").status_code == 400
    assert new_request(client, est_hours="abc").status_code == 400
    assert new_request(client, est_hours=-3).status_code == 400
    assert new_request(client, priority="max").status_code == 400
    assert new_request(client, date_wanted="31/12/2026").status_code == 400
    assert new_request(client, date_requested="2026-05-10", date_wanted="2026-05-01").status_code == 400
    assert new_request(client, title="x" * 201).status_code == 400
    assert client.post("/api/requests", data="x", content_type="text/plain").status_code == 400


def test_request_ref_numbering_and_defaults(client):
    a = new_request(client).get_json()
    b = new_request(client, est_hours="7,5").get_json()
    assert a["ref"] == f"ATL-{Y}-0001" and b["ref"] == f"ATL-{Y}-0002"
    assert b["est_hours"] == 7.5
    assert a["status"] == "nouvelle" and a["priority"] == "normale"
    assert a["events"][0]["type"] == "created"
    old = new_request(client, date_requested="2024-03-01").get_json()
    assert old["ref"] == "ATL-2024-0001"
    # la suppression de la dernière ne doit pas créer de doublon (ref max + 1)
    client.delete(f"/api/requests/{a['id']}")
    c = new_request(client).get_json()
    assert c["ref"] == f"ATL-{Y}-0003"


def test_request_workflow_transitions(client):
    rid = new_request(client).get_json()["id"]
    st = lambda s, **kw: client.post(f"/api/requests/{rid}/status", json={"status": s, **kw})  # noqa: E731
    assert st("terminee").status_code == 409            # nouvelle -> terminée interdit
    assert st("refusee").status_code == 400             # motif obligatoire
    assert st("inconnu").status_code == 400
    assert st("validee").status_code == 200
    assert st("en_cours").status_code == 200
    r = st("terminee").get_json()
    assert r["status"] == "terminee" and r["date_done"] == date.today().isoformat() and not r["is_open"]
    r = st("en_cours").get_json()                       # réouverture
    assert r["date_done"] is None
    assert st("en_cours").status_code == 200            # idempotent
    assert st("annulee", comment="Plus nécessaire").get_json()["status"] == "annulee"
    evs = [e for e in client.get(f"/api/requests/{rid}").get_json()["events"] if e["type"] == "status"]
    assert len(evs) == 5 and "Plus nécessaire" in evs[-1]["text"]
    # changement de statut via PUT interdit
    assert client.put(f"/api/requests/{rid}", json={"status": "nouvelle"}).status_code == 400


def test_request_time_comments_cost(client):
    client.put("/api/settings", json={"hourly_rate": 50})
    rid = new_request(client, material_cost=100).get_json()["id"]
    ev = lambda **kw: client.post(f"/api/requests/{rid}/events", json=kw)  # noqa: E731
    assert ev(type="comment", text="").status_code == 400
    assert ev(type="comment", text="Plan reçu").status_code == 201
    assert ev(type="time", hours=0).status_code == 400
    assert ev(type="time", hours=-1).status_code == 400  # total négatif
    r = ev(type="time", hours=3.5, text="Tournage").get_json()
    assert r["spent_hours"] == 3.5 and r["cost"] == 3.5 * 50 + 100
    r = ev(type="time", hours=-0.5, text="correction").get_json()
    assert r["spent_hours"] == 3.0
    assert ev(type="autre").status_code == 400


def test_request_update_logs_changes(client):
    rid = new_request(client).get_json()["id"]
    r = client.put(f"/api/requests/{rid}", json={"priority": "urgente", "assignee": "T. Roussel"}).get_json()
    assert r["priority"] == "urgente"
    assert any("priorité" in e["text"] and "responsable" in e["text"] for e in r["events"])
    assert client.put(f"/api/requests/{rid}", json={"title": ""}).status_code == 400
    assert client.put(f"/api/requests/{rid}", json={"date_wanted": "2000-01-01"}).status_code == 400
    assert client.put("/api/requests/9999", json={"title": "a"}).status_code == 404


def test_request_filters_and_late(client):
    past = (date.today() - timedelta(days=40)).isoformat()
    late = new_request(client, title="En retard", date_requested=past,
                       date_wanted=(date.today() - timedelta(days=1)).isoformat(), team_code="PMI").get_json()
    assert late["is_late"]
    new_request(client, title="Électronique", service_code="ELEC", priority="urgente")
    assert len(client.get("/api/requests?team=PMI").get_json()) == 1
    assert len(client.get("/api/requests?service=ELEC").get_json()) == 1
    assert len(client.get("/api/requests?q=retard").get_json()) == 1
    assert len(client.get("/api/requests?q=ATL").get_json()) == 2
    assert client.get("/api/requests?sort=priority").get_json()[0]["priority"] == "urgente"
    client.post(f"/api/requests/{late['id']}/status", json={"status": "annulee", "comment": "x"})
    assert len(client.get("/api/requests?open=1").get_json()) == 1
    assert len(client.get("/api/requests?status=annulee").get_json()) == 1
    # caractères spéciaux : pas d'injection
    assert client.get("/api/requests?q=%27%3B%20DROP%20TABLE%20requests%3B--").status_code == 200
    assert len(client.get("/api/requests").get_json()) == 2


# --- investissements ---------------------------------------------------------

def test_investment_amounts_and_basis(client):
    i = new_investment(client, vat_rate=20).get_json()
    assert i["amount_ht"] == 2000 and i["amount_ttc"] == 2400 and i["amount"] == 2400
    assert i["ref"] == f"INV-{Y}-0001"
    client.put("/api/settings", json={"amount_basis": "HT"})
    assert client.get(f"/api/investments/{i['id']}").get_json()["amount"] == 2000


def test_investment_validation(client):
    r = client.post("/api/investments", json={})
    assert {"title", "year", "category_code", "funding_code"} <= set(r.get_json()["fields"])
    assert new_investment(client, year=1990).status_code == 400
    assert new_investment(client, quantity=0).status_code == 400
    assert new_investment(client, quantity=1.5).status_code == 400
    assert new_investment(client, funding_code="NOPE").status_code == 400
    assert new_investment(client, team_code="").status_code == 201        # équipe facultative
    assert new_investment(client, unit_price_ht="12 500,50").get_json()["amount_ht"] == 25001.0
    assert new_investment(client, vat_rate=150).status_code == 400
    assert new_investment(client, priority="P9").status_code == 400


def test_investment_status_postpone_duplicate_delete(client):
    i = new_investment(client).get_json()
    iid = i["id"]
    assert client.post(f"/api/investments/{iid}/status", json={"status": "refuse"}).status_code == 400
    r = client.post(f"/api/investments/{iid}/status", json={"status": "valide"}).get_json()
    assert r["is_committed"]
    r = client.post(f"/api/investments/{iid}/postpone", json={"years": 2, "comment": "Budget"}).get_json()
    assert r["year"] == Y + 2 and r["status"] == "valide"
    assert any("Reporté" in e["text"] for e in r["events"])
    client.post(f"/api/investments/{iid}/status", json={"status": "commande"})
    assert client.post(f"/api/investments/{iid}/postpone", json={}).status_code == 409
    d = client.post(f"/api/investments/{iid}/duplicate", json={"year": Y + 3}).get_json()
    assert d["year"] == Y + 3 and d["status"] == "propose" and d["id"] != iid
    client.post(f"/api/investments/{d['id']}/status", json={"status": "reporte", "comment": "plus tard"})
    r = client.post(f"/api/investments/{d['id']}/postpone", json={"years": 1}).get_json()
    assert r["status"] == "propose" and r["year"] == Y + 4
    assert client.put(f"/api/investments/{iid}", json={"status": "livre"}).status_code == 400
    r = client.put(f"/api/investments/{iid}", json={"year": Y + 1}).get_json()
    assert any(f"année {Y + 2} → {Y + 1}" in e["text"] for e in r["events"])
    assert client.delete(f"/api/investments/{iid}").status_code == 200
    assert client.get(f"/api/investments/{iid}").status_code == 404


def test_investment_filters(client):
    new_investment(client, title="A", year=Y, funding_code="CNRS", team_code="SQ")
    new_investment(client, title="B", year=Y + 1, funding_code="ANR", team_code="")
    assert len(client.get(f"/api/investments?year={Y}").get_json()) == 1
    assert len(client.get(f"/api/investments?from={Y}&to={Y + 1}").get_json()) == 2
    assert len(client.get("/api/investments?funding=ANR").get_json()) == 1
    assert len(client.get("/api/investments?team=_none").get_json()) == 1
    assert len(client.get("/api/investments?q=B").get_json()) == 1


# --- intégration demandes <-> plan -------------------------------------------

def test_request_to_investment_and_links(client):
    rq = new_request(client, title="Besoin fraiseuse", description="Pièces trop grandes").get_json()
    r = client.post(f"/api/requests/{rq['id']}/to-investment", json={})
    assert r.status_code == 400                                   # année, catégorie, financement requis
    r = client.post(f"/api/requests/{rq['id']}/to-investment",
                    json={"year": Y + 1, "category_code": "MACHINE", "funding_code": "CPER", "unit_price_ht": 50000})
    assert r.status_code == 201
    inv = r.get_json()
    assert inv["title"] == "Besoin fraiseuse" and inv["team_code"] == "SQ" and inv["service_code"] == "MECA"
    assert rq["ref"] in inv["justification"] and inv["requests"][0]["id"] == rq["id"]
    det = client.get(f"/api/requests/{rq['id']}").get_json()
    assert det["investments"][0]["ref"] == inv["ref"]
    # lien manuel / doublon / suppression
    rq2 = new_request(client).get_json()
    assert len(client.post(f"/api/investments/{inv['id']}/links", json={"request_id": rq2["id"]}).get_json()["requests"]) == 2
    assert len(client.post(f"/api/investments/{inv['id']}/links", json={"request_id": rq2["id"]}).get_json()["requests"]) == 2
    assert client.post(f"/api/investments/{inv['id']}/links", json={"request_id": "x"}).status_code == 400
    assert client.post(f"/api/investments/{inv['id']}/links", json={"request_id": 999}).status_code == 404
    r = client.delete(f"/api/investments/{inv['id']}/links/{rq2['id']}").get_json()
    assert len(r["requests"]) == 1
    # suppression d'une demande : le lien disparaît (cascade), pas la ligne
    client.delete(f"/api/requests/{rq['id']}")
    assert client.get(f"/api/investments/{inv['id']}").get_json()["requests"] == []
    # création directe avec liens
    rq3 = new_request(client).get_json()
    i2 = new_investment(client, request_ids=[rq3["id"], 4242, "x"]).get_json()
    assert [x["id"] for x in i2["requests"]] == [rq3["id"]]


# --- plan pluriannuel, enveloppes, tableau de bord ---------------------------

def test_plan_matrix_and_budgets(client):
    new_investment(client, year=Y, category_code="MACHINE", funding_code="CNRS", quantity=1, unit_price_ht=1000, vat_rate=0)
    v = new_investment(client, year=Y, category_code="MESURE", funding_code="CNRS", quantity=1, unit_price_ht=500, vat_rate=0).get_json()
    client.post(f"/api/investments/{v['id']}/status", json={"status": "valide"})
    rf = new_investment(client, year=Y + 1, category_code="MACHINE", funding_code="ANR", quantity=1, unit_price_ht=9999, vat_rate=0).get_json()
    client.post(f"/api/investments/{rf['id']}/status", json={"status": "refuse", "comment": "non"})
    new_investment(client, year=Y + 2, category_code="MACHINE", funding_code="ANR", quantity=1, unit_price_ht=2000, vat_rate=0, team_code="")
    p = client.get(f"/api/plan?from={Y}&to={Y + 2}&group=category").get_json()
    assert p["years"] == [Y, Y + 1, Y + 2]
    tot = p["totals"]
    assert tot[str(Y)]["planned"] == 1500 and tot[str(Y)]["committed"] == 500
    assert tot[str(Y + 1)]["planned"] == 0                       # refusé exclu
    machine = next(r for r in p["rows"] if r["code"] == "MACHINE")
    assert machine["total"] == 3000
    pt = client.get(f"/api/plan?from={Y}&to={Y + 2}&group=team").get_json()
    assert any(r["code"] == "_none" and r["label"] == "Non affecté" for r in pt["rows"])
    assert client.get("/api/plan?group=xxx").status_code == 400
    assert client.get("/api/plan?from=2030&to=2020").status_code == 400
    assert client.get("/api/plan?from=abc").status_code == 400
    assert client.get(f"/api/plan?group=priority&from={Y}&to={Y}").status_code == 200
    # enveloppes
    r = client.put("/api/budgets", json={"items": [{"year": Y, "funding_code": "CNRS", "amount": 1200}]})
    assert r.status_code == 200
    client.put("/api/budgets", json={"items": [{"year": Y, "funding_code": "CNRS", "amount": "1 000"}]})
    b = client.get(f"/api/budgets?from={Y}&to={Y}").get_json()
    cnrs = next(f for f in b["fundings"] if f["code"] == "CNRS")["years"][str(Y)]
    assert cnrs == {"envelope": 1000, "planned": 1500, "committed": 500, "remaining": -500}
    assert client.put("/api/budgets", json={"items": [{"year": Y, "funding_code": "NOPE", "amount": 1}]}).status_code == 400
    assert client.put("/api/budgets", json={"items": "x"}).status_code == 400
    assert client.get(f"/api/plan?from={Y}&to={Y}").get_json()["envelopes"][str(Y)] == 1000


def test_dashboard(client):
    assert client.get("/api/dashboard").get_json()["requests"]["open"] == 0   # base vide
    a = new_request(client, priority="urgente", est_hours=10).get_json()
    client.post(f"/api/requests/{a['id']}/events", json={"type": "time", "hours": 4})
    b = new_request(client).get_json()
    for s in ("validee", "en_cours", "terminee"):
        client.post(f"/api/requests/{b['id']}/status", json={"status": s})
    d = client.get("/api/dashboard").get_json()
    assert d["requests"]["open"] == 1 and d["requests"]["done_year"] == 1
    assert d["requests"]["avg_lead_days"] == 0
    assert d["requests"]["load_by_service"]["MECA"]["remaining_hours"] == 6
    assert d["requests"]["attention"][0]["id"] == a["id"]
    assert d["requests"]["by_team_year"]["SQ"]["count"] == 2


def test_demo_seed(demo_client):
    d = demo_client.get("/api/dashboard").get_json()
    assert d["requests"]["open"] > 0 and d["investments"]["planned"] > 0 and d["investments"]["envelope"] > 0
    assert len(demo_client.get("/api/requests").get_json()) == 14


def test_demo_seed_not_applied_twice(tmp_path):
    db = str(tmp_path / "d.db")
    create_app({"DATABASE": db, "SEED_DEMO": True})
    c = create_app({"DATABASE": db, "SEED_DEMO": True}).test_client()
    assert len(c.get("/api/requests").get_json()) == 14


# --- exports / imports / sauvegarde -------------------------------------------

def test_csv_exports(demo_client):
    r = demo_client.get("/api/export/requests.csv")
    t = r.get_data(as_text=True)
    assert r.mimetype == "text/csv" and t.startswith("﻿Référence;Projet;Titre")
    assert "Systèmes Quantiques" in t
    t = demo_client.get("/api/export/investments.csv").get_data(as_text=True)
    assert "Prix unitaire HT" in t and "Centre d'usinage" in t


def _upload(client, url, content, name="f.csv"):
    if isinstance(content, str):
        content = content.encode("utf-8")
    return client.post(url, data={"file": (io.BytesIO(content), name)}, content_type="multipart/form-data")


def test_import_investments_roundtrip(demo_client, client):
    csv_bytes = demo_client.get("/api/export/investments.csv").data
    r = _upload(client, "/api/import/investments?dry_run=1", csv_bytes)
    assert r.status_code == 200 and r.get_json()["valid"] == 13 and not r.get_json()["errors"]
    assert client.get("/api/investments").get_json() == []          # dry-run n'écrit rien
    r = _upload(client, "/api/import/investments", csv_bytes)
    assert r.status_code == 201 and r.get_json()["count"] == 13
    a = sorted((i["title"], i["amount_ht"], i["status"]) for i in demo_client.get("/api/investments").get_json())
    b = sorted((i["title"], i["amount_ht"], i["status"]) for i in client.get("/api/investments").get_json())
    assert a == b


def test_import_investments_flexible_and_errors(client):
    simple = f"Exercice,Désignation,Financeur,Catégorie,Montant TTC,Equipe\n{Y},Pompe,cnrs,Vide & cryogénie,1200,pmi\n"
    r = _upload(client, "/api/import/investments", simple)
    assert r.status_code == 201, r.get_json()
    i = client.get("/api/investments").get_json()[0]
    assert i["funding_code"] == "CNRS" and i["team_code"] == "PMI" and i["amount_ttc"] == 1200
    bad = f"Année;Intitulé;Financement;Catégorie\n{Y};Ok;CNRS;Machine-outil\nabc;Ko;INCONNU;Machine-outil\n"
    r = _upload(client, "/api/import/investments", bad)
    assert r.status_code == 400
    errs = r.get_json()["errors"]
    assert errs[0]["line"] == 3 and "funding_code" in errs[0]["fields"]
    assert len(client.get("/api/investments").get_json()) == 1      # tout ou rien
    assert _upload(client, "/api/import/investments", "Nom;Prix\nx;1\n").status_code == 400
    assert _upload(client, "/api/import/investments", "").status_code == 400
    assert client.post("/api/import/investments").status_code == 400
    latin = f"Année;Intitulé;Financement;Catégorie\n{Y};Étuve;CNRS;Outillage & consommables durables\n".encode("cp1252")
    assert _upload(client, "/api/import/investments", latin).status_code == 201
    assert _upload(client, "/api/import/investments", "Année;Intitulé;Financement;Catégorie\n").status_code == 400


def test_backup_restore(demo_client, client):
    dump = demo_client.get("/api/export/backup.json").data
    new_request(client, title="sera écrasée")
    r = _upload(client, "/api/import/backup", dump, "b.json")
    assert r.status_code == 200, r.get_json()
    assert len(client.get("/api/requests").get_json()) == 14
    assert client.get("/api/dashboard").get_json()["investments"]["envelope"] > 0
    # numérotation continue après restauration
    refs = [r["ref"] for r in client.get("/api/requests").get_json()]
    nr = new_request(client).get_json()["ref"]
    assert nr not in refs and nr.startswith(f"ATL-{Y}-")
    assert _upload(client, "/api/import/backup", b"{not json", "b.json").status_code == 400
    assert _upload(client, "/api/import/backup", json.dumps({"format": "autre"}), "b.json").status_code == 400
    broken = json.loads(dump)
    broken["tables"]["investment_requests"] = [{"investment_id": 999, "request_id": 999}]
    assert _upload(client, "/api/import/backup", json.dumps(broken), "b.json").status_code == 400
    assert len(client.get("/api/requests").get_json()) == 15        # rollback : rien perdu


# --- authentification optionnelle --------------------------------------------

def test_password_mode(tmp_path):
    c = create_app({"DATABASE": str(tmp_path / "a.db"), "PASSWORD": "s3cret", "SECRET_KEY": "k"}).test_client()
    m = c.get("/api/meta").get_json()
    assert m["auth_required"] and "refs" not in m
    assert c.get("/api/requests").status_code == 401
    assert c.post("/api/login", json={"password": "faux"}).status_code == 401
    assert c.post("/api/login", json={"password": "s3cret"}).status_code == 200
    assert c.get("/api/requests").status_code == 200
    c.post("/api/logout")
    assert c.get("/api/requests").status_code == 401


def test_other_instance_config(tmp_path):
    a = create_app({"DATABASE": str(tmp_path / "x.db"), "INSTANCE_CONFIG": "config/instance.example.json"})
    m = a.test_client().get("/api/meta").get_json()
    assert m["branding"]["org_short"] == "MONLABO"
    assert [t["code"] for t in m["refs"]["team"]] == ["EQ1", "EQ2"]
    r = a.test_client().post("/api/requests", json={"title": "t", "team_code": "EQ1", "requester": "x",
                                                     "service_code": "ATELIER", "kind": "fabrication"})
    assert r.get_json()["ref"].startswith("DEM-")


def test_security_headers(client):
    r = client.get("/")
    assert "default-src 'self'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"
