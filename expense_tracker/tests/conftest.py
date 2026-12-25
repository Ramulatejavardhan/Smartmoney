import pytest
from flask import g

from app import create_app
from app.extensions import db


@pytest.fixture()
def app():
    app = create_app("testing")

    @app.before_request
    def _fresh_login_state():
        # The fixture keeps one app context open so tests can query the DB; Flask-Login caches the
        # user on `g`, which would leak between test clients. In production every request gets its own.
        g.pop("_login_user", None)

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, name="Asha", email="asha@example.com", password="password123"):
    return client.post("/register", data={"name": name, "email": email, "password": password,
                                          "confirm": password}, follow_redirects=True)


@pytest.fixture()
def user(client):
    register(client)
    return client


@pytest.fixture()
def other_client(app):
    c = app.test_client()
    register(c, name="Ben", email="ben@example.com")
    return c
