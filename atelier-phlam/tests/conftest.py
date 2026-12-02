import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402


@pytest.fixture
def app(tmp_path):
    return create_app({"DATABASE": str(tmp_path / "test.db"), "SECRET_KEY": "test", "PASSWORD": ""})


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def demo_client(tmp_path):
    a = create_app({"DATABASE": str(tmp_path / "demo.db"), "SECRET_KEY": "t", "PASSWORD": "", "SEED_DEMO": True})
    return a.test_client()


def new_request(client, **kw):
    data = {"title": "Pièce test", "team_code": "SQ", "requester": "A. Test", "service_code": "MECA",
            "kind": "fabrication", "est_hours": 10}
    data.update(kw)
    return client.post("/api/requests", json=data)


def new_investment(client, **kw):
    from datetime import date
    data = {"title": "Machine test", "year": date.today().year, "category_code": "MACHINE",
            "funding_code": "CNRS", "quantity": 2, "unit_price_ht": 1000, "team_code": "COMMUN"}
    data.update(kw)
    return client.post("/api/investments", json=data)
