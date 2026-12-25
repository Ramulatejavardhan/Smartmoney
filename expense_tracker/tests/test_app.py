import json
from datetime import date, timedelta
from decimal import Decimal
from app import create_app, services
from app.extensions import db
from app.models import Budget, Expense, Income, User
from tests.conftest import register
def add_expense(c, title="Lunch", amount="250.50", category="Food", day=None, method="Cash", desc=""):
    return c.post("/expenses/add", data={"title": title, "amount": amount, "category": category,
                                          "date": (day or date.today()).isoformat(),
                                          "payment_method": method, "description": desc},
                  follow_redirects=True).data
def add_income(c, title="Salary", amount="50000", category="Salary", day=None):
    return c.post("/income/add", data={"title": title, "amount": amount, "category": category,
                                        "date": (day or date.today()).isoformat()}, follow_redirects=True).data


# ---------- auth ----------
def test_protected_pages_redirect_to_login(client):
    for url in ["/dashboard", "/expenses/", "/income/", "/budgets/", "/reports/", "/reports/export.csv"]:
        r = client.get(url)
        assert r.status_code == 302 and "/login" in r.headers["Location"], url


def test_register_login_logout(client):
    r = register(client)
    assert b"Dashboard" in r.data
    user = User.query.filter_by(email="asha@example.com").one()
    assert user.password_hash != "password123" and user.check_password("password123")
    client.post("/logout")
    assert client.get("/dashboard").status_code == 302
    r = client.post("/login", data={"email": "ASHA@example.com", "password": "password123"}, follow_redirects=True)
    assert b"Dashboard" in r.data


def test_wrong_password_and_validation(client):
    register(client)
    client.post("/logout")
    r = client.post("/login", data={"email": "asha@example.com", "password": "nope"})
    assert b"Invalid email or password" in r.data
    r = client.post("/register", data={"name": "X", "email": "bad", "password": "short", "confirm": "other"})
    assert r.data.count(b"invalid-feedback") >= 3


def test_duplicate_email_rejected(client):
    register(client)
    client.post("/logout")
    r = register(client, name="Other", email="Asha@Example.com")
    assert b"already exists" in r.data
    assert User.query.count() == 1


def test_open_redirect_blocked(client):
    register(client)
    client.post("/logout")
    r = client.post("/login?next=//evil.com", data={"email": "asha@example.com", "password": "password123"})
    assert r.headers["Location"].endswith("/dashboard")
    client.post("/logout")
    r = client.post("/login?next=/expenses/", data={"email": "asha@example.com", "password": "password123"})
    assert r.headers["Location"].endswith("/expenses/")


# ---------- expenses ----------
def test_expense_crud(user):
    assert b"Expense added" in add_expense(user, desc="with dal")
    e = Expense.query.one()
    assert e.amount == Decimal("250.50") and e.user_id == 1 and e.description == "with dal"
    assert b"Lunch" in user.get("/expenses/").data
    r = user.post(f"/expenses/{e.id}/edit", data={"title": "Dinner", "amount": "300", "category": "Food",
                                                  "date": date.today().isoformat(), "payment_method": "UPI"},
                  follow_redirects=True)
    assert b"Expense updated" in r.data
    db.session.refresh(e)
    assert (e.title, e.amount, e.payment_method) == ("Dinner", Decimal("300.00"), "UPI")
    assert b"Expense deleted" in user.post(f"/expenses/{e.id}/delete", follow_redirects=True).data
    assert Expense.query.count() == 0


def test_expense_validation(user):
    bad = [("0", "amount"), ("-5", "amount"), ("abc", "amount"), ("NaN", "amount"), ("Infinity", "amount"),
           ("1.234", "amount"), ("99999999999", "amount")]
    for amount, _ in bad:
        r = add_expense(user, amount=amount)
        assert b"invalid-feedback" in r, amount
    assert b"invalid-feedback" in add_expense(user, title="")
    assert b"invalid-feedback" in add_expense(user, category="")
    assert b"invalid-feedback" in add_expense(user, method="Bitcoin")
    r = user.post("/expenses/add", data={"title": "x", "amount": "5", "category": "Food", "date": "not-a-date",
                                          "payment_method": "Cash"})
    assert b"invalid-feedback" in r.data
    assert Expense.query.count() == 0


def test_filters_and_search(user):
    t = date.today()
    add_expense(user, "Coffee beans", "100", "Food", t, "Cash")
    add_expense(user, "Bus pass", "500", "Transport", t - timedelta(days=40), "Card", "monthly 100%_pass")
    add_expense(user, "Pizza", "400", "Food", t - timedelta(days=2), "UPI")
    body = lambda q: user.get("/expenses/?" + q).data
    assert b"Coffee beans" in body("q=coffee") and b"Pizza" not in body("q=coffee")
    assert b"Bus pass" in body("q=100%25_")          # LIKE wildcards are escaped, literal match works
    assert b"Coffee beans" not in body("q=%25")       # '%' alone must not match everything
    r = body("category=Food")
    assert b"Pizza" in r and b"Bus pass" not in r
    r = body("payment_method=Card")
    assert b"Bus pass" in r and b"Pizza" not in r
    r = body(f"start={(t - timedelta(days=5)).isoformat()}&end={t.isoformat()}")
    assert b"Pizza" in r and b"Bus pass" not in r
    assert b"Ignored an invalid" in body("start=garbage")


def test_pagination(user):
    for i in range(20):
        add_expense(user, f"Item{i:02d}", "10")
    assert b"Page 1 of 2" in user.get("/expenses/").data
    assert b"Item00" in user.get("/expenses/?page=2").data
    assert user.get("/expenses/?page=99").status_code == 200


# ---------- isolation ----------
def test_users_cannot_touch_each_others_records(user, other_client):
    add_expense(user, "Secret")
    add_income(user)
    e, i = Expense.query.one(), Income.query.one()
    assert b"Secret" not in other_client.get("/expenses/").data
    assert other_client.get(f"/expenses/{e.id}/edit").status_code == 404
    assert other_client.post(f"/expenses/{e.id}/edit", data={"title": "h", "amount": "1", "category": "x",
                             "date": "2026-01-01", "payment_method": "Cash"}).status_code == 404
    assert other_client.post(f"/expenses/{e.id}/delete").status_code == 404
    assert other_client.post(f"/income/{i.id}/delete").status_code == 404
    assert Expense.query.count() == 1 and Income.query.count() == 1
    assert b"Secret" not in other_client.get("/reports/export.csv").data
    assert b"Secret" not in other_client.get("/dashboard").data


# ---------- income ----------
def test_income_crud_and_filter(user):
    t = date.today()
    add_income(user, "Paycheck", "50000", "Salary", t)
    add_income(user, "Gig", "7000", "Freelance", t - timedelta(days=60))
    assert b"Income added" in add_income(user, "Gift", "100", "Gift", t)
    i = Income.query.filter_by(title="Gig").one()
    assert b"Gig" in user.get("/income/?category=Freelance").data
    assert b"Paycheck" not in user.get("/income/?category=Freelance").data
    r = user.post(f"/income/{i.id}/edit", data={"title": "Gig2", "amount": "8000.5", "category": "Freelance",
                                                "date": i.date.isoformat()}, follow_redirects=True)
    assert b"Income updated" in r.data
    db.session.refresh(i)
    assert i.amount == Decimal("8000.50")
    user.post(f"/income/{i.id}/delete")
    assert Income.query.count() == 2


# ---------- dashboard numbers ----------
def test_dashboard_numbers_and_chart_data(user):
    t = date.today()
    add_income(user, amount="1000")
    add_expense(user, amount="200", category="Food")
    add_expense(user, amount="300", category="Rent")
    d = services.dashboard_data(1)
    assert (d["total_income"], d["total_expense"], d["balance"]) == (1000, 500, 500)
    assert d["month_expense"] == 500 and d["top_category"] == ("Rent", Decimal("300.00"))
    assert d["charts"]["categories"] == {"labels": ["Rent", "Food"], "values": [300.0, 200.0]}
    assert d["charts"]["monthly"]["income"][-1] == 1000.0 and d["charts"]["monthly"]["expense"][-1] == 500.0
    assert len(d["charts"]["monthly"]["labels"]) == 6 and len(d["charts"]["trend"]["values"]) == 30
    assert d["charts"]["trend"]["values"][-1] == 500.0
    r = user.get("/dashboard")
    assert r.status_code == 200 and b"\xe2\x82\xb9500.00" in r.data and b"chart-data" in r.data
    payload = r.data.split(b'id="chart-data">')[1].split(b"</script>")[0]
    assert json.loads(payload)["categories"]["values"] == [300.0, 200.0]


def test_empty_dashboard_renders(user):
    r = user.get("/dashboard")
    assert r.status_code == 200 and b"No transactions yet" in r.data


def test_month_comparison(user):
    t = date.today()
    first = t.replace(day=1)
    last_month = first - timedelta(days=1)
    add_expense(user, amount="100", day=last_month)
    add_expense(user, amount="150", day=t)
    d = services.dashboard_data(1)
    assert d["prev_expense"] == 100 and round(d["change_percent"]) == 50


# ---------- budgets ----------
def test_budget_set_update_status_delete(user):
    post = lambda cat, amt: user.post("/budgets/", data={"category": cat, "amount": amt}, follow_redirects=True).data
    assert b"Budget saved" in post("Food", "1000")
    post("Food", "500")  # update, not duplicate
    post("", "2000")     # overall
    assert Budget.query.count() == 2
    assert Budget.query.filter_by(category="Food").one().amount == Decimal("500.00")
    add_expense(user, amount="450", category="food")  # case-insensitive match
    st = {b["label"]: b for b in services.budget_status(1, date.today().year, date.today().month)}
    assert st["Food"]["state"] == "warning" and round(st["Food"]["percent"]) == 90
    add_expense(user, amount="100", category="Food")
    st = {b["label"]: b for b in services.budget_status(1, date.today().year, date.today().month)}
    assert st["Food"]["state"] == "exceeded" and st["Food"]["over"] == 50
    assert st["Overall monthly budget"]["state"] == "ok"
    assert b"Food exceeded" in user.get("/dashboard").data or b"exceeded" in user.get("/budgets/").data
    bid = Budget.query.filter_by(category="Food").one().id
    user.post(f"/budgets/{bid}/delete")
    assert Budget.query.count() == 1


def test_budget_isolation(user, other_client):
    user.post("/budgets/", data={"category": "Gym", "amount": "100"})
    bid = Budget.query.one().id
    assert other_client.post(f"/budgets/{bid}/delete").status_code == 404
    assert b"Gym" not in other_client.get("/budgets/").data


# ---------- reports ----------
def test_reports_and_unusual_spending(user):
    t = date.today()
    cur = t.replace(day=1)
    m1, m2 = cur - timedelta(days=5), cur - timedelta(days=40)
    add_expense(user, amount="100", category="Food", day=m2)
    add_expense(user, amount="100", category="Food", day=m1.replace(day=1))
    add_expense(user, amount="300", category="Food", day=t)     # 3x the 100 average -> unusual
    add_expense(user, amount="50", category="Rent", day=t)      # no history -> not flagged
    add_income(user, amount="1000", day=t)
    month, found = services.unusual_spending(1)
    assert month == cur and [f["category"] for f in found] == ["Food"]
    r = user.get("/reports/")
    assert r.status_code == 200 and b"above usual" in r.data and b"Date-wise report" in r.data
    r = user.get("/reports/?start=1900-01-01&end=2999-12-31")
    assert b"Food" in r.data
    assert b"swapped" in user.get(f"/reports/?start={t.isoformat()}&end=2000-01-01").data


def test_csv_export(user):
    t = date.today()
    add_expense(user, title="=HYPERLINK(\"x\")", amount="10")
    add_income(user, amount="99")
    r = user.get("/reports/export.csv")
    assert r.mimetype == "text/csv" and "attachment" in r.headers["Content-Disposition"]
    text = r.data.decode("utf-8-sig")
    assert text.splitlines()[0] == "Date,Type,Title,Category,Payment method,Amount,Description"
    assert "'=HYPERLINK" in text and ",Income,Salary," in text and ",99.00," in text
    only = user.get("/reports/export.csv?type=income").data.decode("utf-8-sig")
    assert "Expense" not in only and "Income" in only


# ---------- misc ----------
def test_error_pages(user):
    r = user.get("/nope")
    assert r.status_code == 404 and b"Page not found" in r.data
    anon = create_app("testing").test_client()
    assert b"Page not found" in anon.get("/nope").data


def test_logout_requires_post(user):
    assert user.get("/logout").status_code == 405


def test_csrf_enforced_when_enabled():
    app = create_app("testing", {"WTF_CSRF_ENABLED": True})
    with app.app_context():
        db.create_all()
        c = app.test_client()
        r = c.post("/register", data={"name": "A", "email": "a@b.co", "password": "password123",
                                      "confirm": "password123"})
        assert r.status_code == 400 and User.query.count() == 0


def test_production_requires_secret_key(monkeypatch):
    import pytest
    monkeypatch.delenv("SECRET_KEY", raising=False)
    import config
    monkeypatch.setattr(config.Config, "SECRET_KEY", None)
    with pytest.raises(RuntimeError):
        create_app("production", {"SQLALCHEMY_DATABASE_URI": "sqlite://"})


def test_database_uri_building(monkeypatch):
    import config
    for k in ("DATABASE_URL", "DB_USER", "DB_NAME", "DB_PASSWORD", "DB_HOST", "DB_PORT"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("DATABASE_URL", "mysql://u:p@h:3306/d")
    assert config.build_database_uri() == "mysql+pymysql://u:p@h:3306/d"
    monkeypatch.delenv("DATABASE_URL")
    monkeypatch.setenv("DB_USER", "u@x"); monkeypatch.setenv("DB_NAME", "d"); monkeypatch.setenv("DB_PASSWORD", "p:/w")
    assert config.build_database_uri() == "mysql+pymysql://u%40x:p%3A%2Fw@127.0.0.1:3306/d?charset=utf8mb4"
    monkeypatch.delenv("DB_USER")
    import pytest
    with pytest.raises(RuntimeError):
        config.build_database_uri()


def test_legacy_import(app, tmp_path, user):
    tx = tmp_path / "t.json"
    tx.write_text(json.dumps([
        {"id": 1, "type": "expense", "amount": 120.5, "category": "Food", "description": "Tea", "date": "2026-01-05"},
        {"id": 2, "type": "income", "amount": 900, "category": "Salary", "description": "", "date": "2026-01-01"},
        {"id": 3, "type": "bogus", "amount": 1, "category": "x", "description": "", "date": "2026-01-01"},
        {"id": 4, "type": "expense", "amount": -4, "category": "x", "description": "", "date": "2026-01-01"}]))
    bj = tmp_path / "b.json"
    bj.write_text(json.dumps({"Food": 3000}))
    res = app.test_cli_runner().invoke(args=["import-legacy", "--email", "asha@example.com",
                                             "--transactions", str(tx), "--budgets", str(bj)])
    assert "Imported 2 transactions (2 skipped) and 1 budgets" in res.output, res.output
    assert Expense.query.one().title == "Tea" and Income.query.one().title == "Salary"
    assert Budget.query.one().amount == Decimal("3000.00")
