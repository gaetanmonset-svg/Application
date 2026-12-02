"""Projets : regroupement des demandes d'atelier et des achats."""
import io
import json
import sqlite3
from datetime import date

from conftest import new_investment, new_request

from app import create_app

Y = date.today().year


def new_project(client, **kw):
    data = {"title": "Banc test", "team_code": "PHOT", "lead": "M. Bernard"}
    data.update(kw)
    return client.post("/api/projects", json=data)


def test_project_create_validation_and_ref(client):
    r = client.post("/api/projects", json={})
    assert r.status_code == 400 and "title" in r.get_json()["fields"]
    assert new_project(client, team_code="NOPE").status_code == 400
    assert new_project(client, date_start="2026-05-10", date_target="2026-05-01").status_code == 400
    p = new_project(client).get_json()
    assert p["ref"] == f"PRJ-{Y}-0001" and p["status"] == "preparation" and p["requests"] == []
    assert new_project(client).get_json()["ref"] == f"PRJ-{Y}-0002"
    assert p["events"][0]["type"] == "created"


def test_requests_and_purchases_roll_up_into_project(client):
    pid = new_project(client).get_json()["id"]
    a = new_request(client, project_id=pid, est_hours=10).get_json()
    new_request(client, project_id=pid, est_hours=6)
    new_request(client)  # hors projet
    assert a["project_id"] == pid and a["project_title"] == "Banc test"
    client.post(f"/api/requests/{a['id']}/events", json={"type": "time", "hours": 4})
    client.post(f"/api/requests/{a['id']}/status", json={"status": "en_cours"})
    client.post(f"/api/requests/{a['id']}/status", json={"status": "terminee"})
    new_investment(client, project_id=pid, quantity=1, unit_price_ht=1000)
    p = client.get(f"/api/projects/{pid}").get_json()
    assert p["requests"] and len(p["requests"]) == 2 and len(p["investments"]) == 1
    assert p["requests_done"] == 1 and p["requests_open"] == 1 and p["progress"] == 50
    assert p["est_hours"] == 16 and p["spent_hours"] == 4 and p["remaining_hours"] == 6
    assert p["purchases"] == 1 and p["purchase_amount"] == 1200  # TTC
    # filtres
    assert len(client.get(f"/api/requests?project={pid}").get_json()) == 2
    assert len(client.get("/api/requests?project=_none").get_json()) == 1
    assert len(client.get(f"/api/investments?project={pid}").get_json()) == 1
    # liste avec agrégats
    lst = client.get("/api/projects").get_json()
    assert lst[0]["requests_count"] == 2
    assert p["requests_count"] == 2  # le compteur n'est pas écrasé par la liste détaillée
    # historique du projet
    texts = " ".join(e["text"] for e in p["events"])
    assert a["ref"] in texts and "Achat" in texts


def test_request_project_validation_and_move(client):
    p1 = new_project(client, title="P1").get_json()["id"]
    p2 = new_project(client, title="P2").get_json()["id"]
    assert new_request(client, project_id=99999).status_code == 400
    assert new_request(client, project_id="abc").status_code == 400
    r = new_request(client, project_id=p1).get_json()
    r2 = client.put(f"/api/requests/{r['id']}", json={"project_id": p2}).get_json()
    assert r2["project_id"] == p2
    assert any("projet" in e["text"] for e in r2["events"] if e["type"] == "edit")
    assert any("retiré" in e["text"] for e in client.get(f"/api/projects/{p1}").get_json()["events"])
    # sortir du projet
    assert client.put(f"/api/requests/{r['id']}", json={"project_id": None}).get_json()["project_id"] is None


def test_project_status_and_closed_project(client):
    pid = new_project(client).get_json()["id"]
    assert client.post(f"/api/projects/{pid}/status", json={"status": "zzz"}).status_code == 400
    assert client.post(f"/api/projects/{pid}/status", json={"status": "abandonne"}).status_code == 400
    r = new_request(client, project_id=pid).get_json()
    p = client.post(f"/api/projects/{pid}/status", json={"status": "termine"}).get_json()
    assert p["status"] == "termine" and p["date_end"] == date.today().isoformat() and not p["is_open"]
    # projet clos : on ne peut plus y ajouter, mais une demande existante reste modifiable
    assert new_request(client, project_id=pid).status_code == 400
    assert client.put(f"/api/requests/{r['id']}", json={"title": "ok", "project_id": pid}).status_code == 200
    assert client.put(f"/api/projects/{pid}", json={"status": "actif"}).status_code == 400
    assert client.get("/api/projects?open=1").get_json() == []


def test_project_comment_update_delete(client):
    pid = new_project(client).get_json()["id"]
    assert client.post(f"/api/projects/{pid}/events", json={"text": ""}).status_code == 400
    assert client.post(f"/api/projects/{pid}/events", json={"text": "Réunion de lancement"}).status_code == 201
    p = client.put(f"/api/projects/{pid}", json={"title": "Nouveau nom", "date_target": "2030-01-01"}).get_json()
    assert p["title"] == "Nouveau nom" and any(e["type"] == "edit" for e in p["events"])
    r = new_request(client, project_id=pid).get_json()
    i = new_investment(client, project_id=pid).get_json()
    assert client.delete(f"/api/projects/{pid}").status_code == 200
    assert client.get(f"/api/projects/{pid}").status_code == 404
    # demandes et achats conservés, simplement hors projet
    assert client.get(f"/api/requests/{r['id']}").get_json()["project_id"] is None
    assert client.get(f"/api/investments/{i['id']}").get_json()["project_id"] is None


def test_request_to_investment_inherits_project(client):
    pid = new_project(client).get_json()["id"]
    r = new_request(client, project_id=pid).get_json()
    inv = client.post(f"/api/requests/{r['id']}/to-investment",
                      json={"year": Y, "category_code": "MESURE", "funding_code": "CNRS", "unit_price_ht": 10}).get_json()
    assert inv["project_id"] == pid


def test_dashboard_is_project_centric(demo_client):
    d = demo_client.get("/api/dashboard").get_json()
    p = d["projects"]
    assert p["open"] >= 4 and p["list"] and "progress" in p["list"][0]
    assert isinstance(p["requests_without_project"], int)
    assert all(x["status"] in ("actif", "preparation", "en_pause") for x in p["list"])


def test_backup_restore_keeps_projects(demo_client):
    dump = demo_client.get("/api/export/backup.json").get_json()
    n = len(dump["tables"]["projects"])
    assert n >= 4 and dump["schema_version"] == 2
    linked = sum(1 for r in dump["tables"]["requests"] if r["project_id"])
    assert linked >= 8
    data = {"file": (io.BytesIO(json.dumps(dump).encode()), "b.json")}
    assert demo_client.post("/api/import/backup", data=data, content_type="multipart/form-data").status_code == 200
    assert len(demo_client.get("/api/projects").get_json()) == n


def test_old_database_is_migrated(tmp_path):
    """Une base v1 (sans projets) est mise à niveau au démarrage, sans perte."""
    path = tmp_path / "v1.db"
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
        INSERT INTO meta VALUES ('schema_version', '1');
        CREATE TABLE requests (id INTEGER PRIMARY KEY, ref TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '', team_code TEXT NOT NULL, requester TEXT NOT NULL,
            requester_email TEXT NOT NULL DEFAULT '', service_code TEXT NOT NULL, kind TEXT NOT NULL,
            priority TEXT NOT NULL DEFAULT 'normale', status TEXT NOT NULL DEFAULT 'nouvelle',
            assignee TEXT NOT NULL DEFAULT '', date_requested TEXT NOT NULL, date_wanted TEXT, date_done TEXT,
            est_hours REAL NOT NULL DEFAULT 0, spent_hours REAL NOT NULL DEFAULT 0,
            material_cost REAL NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        INSERT INTO requests(ref,title,team_code,requester,service_code,kind,date_requested,created_at,updated_at)
            VALUES ('ATL-2025-0001','Ancienne','SQ','X','MECA','fabrication','2025-01-01','t','t');
    """)
    conn.commit()
    conn.close()
    c = create_app({"DATABASE": str(path), "SECRET_KEY": "t", "PASSWORD": ""}).test_client()
    reqs = c.get("/api/requests").get_json()
    assert reqs[0]["title"] == "Ancienne" and reqs[0]["project_id"] is None
    pid = new_project(c).get_json()["id"]
    assert c.put(f"/api/requests/{reqs[0]['id']}", json={"project_id": pid}).status_code == 200
