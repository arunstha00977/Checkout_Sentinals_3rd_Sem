"""Tests for the audit log page in the admin panel."""
import pytest

from db import execute, query
from test_audit_log import make_user


@pytest.fixture
def admin_id(app, client):
    """The test client is logged in as the admin 'boss'."""
    user_id = make_user(app, "boss", role="admin")
    client.post("/auth/login", data={"username": "boss", "password": "Str0ng#Pass"})
    return user_id


def add_entry(app, username="boss", action="product_update", target="product", details="", admin_id=None):
    with app.app_context():
        execute("""INSERT INTO admin_audit_log
                       (admin_id, admin_username, action, target_type, target_id, details, ip_address)
                   VALUES (%s, %s, %s, %s, 1, %s, '10.0.0.7')""",
                (admin_id, username, action, target, details))


def page_text(client, url="/admin/audit"):
    response = client.get(url)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_empty_log(client, admin_id):
    assert "No admin changes recorded yet." in page_text(client)


def test_real_admin_action_shows_up(client, admin_id):
    client.post("/admin/alerts/new", data={"severity": "low", "description": "Phishing email reported"})
    html = page_text(client)
    assert "Alert create" in html
    assert "low: Phishing email reported" in html
    assert "127.0.0.1" in html
    assert "(deleted account)" not in html


def test_newest_entry_comes_first(app, client, admin_id):
    add_entry(app, details="older change")
    add_entry(app, details="newer change")
    html = page_text(client)
    assert html.index("newer change") < html.index("older change")


def test_filter_by_admin_and_target(app, client, admin_id):
    add_entry(app, "boss", details="boss product")
    add_entry(app, "boss", "user_update", "user", details="boss user")
    add_entry(app, "rita", details="rita product")

    html = page_text(client, "/admin/audit?admin=boss")
    assert "boss product" in html and "boss user" in html and "rita product" not in html
    html = page_text(client, "/admin/audit?target=product")
    assert "boss product" in html and "rita product" in html and "boss user" not in html
    html = page_text(client, "/admin/audit?admin=boss&target=product")
    assert "boss product" in html and "boss user" not in html and "rita product" not in html
    assert "No entries match this filter." in page_text(client, "/admin/audit?admin=rita&target=sale")


def test_unknown_filter_values_are_ignored(app, client, admin_id):
    add_entry(app, details="still here")
    assert "still here" in page_text(client, "/admin/audit?admin=' OR 1=1 --&target=nonsense")


def test_pages(app, client, admin_id):
    for number in range(30):
        add_entry(app, details=f"change-{number:02d}")
    first = page_text(client, "/admin/audit?admin=boss")
    assert "Page 1 of 2" in first
    assert "change-29" in first and "change-05" in first and "change-04" not in first
    assert "admin=boss&amp;page=2" in first      # the filter is kept when moving between pages
    second = page_text(client, "/admin/audit?admin=boss&page=2")
    assert "change-04" in second and "change-00" in second and "change-05" not in second


@pytest.mark.parametrize("page, shown", [("0", 1), ("-3", 1), ("abc", 1), ("999", 2)])
def test_strange_page_numbers_stay_in_range(app, client, admin_id, page, shown):
    for _ in range(26):
        add_entry(app)
    assert f"Page {shown} of 2" in page_text(client, f"/admin/audit?page={page}")


def test_details_are_escaped(app, client, admin_id):
    add_entry(app, details="<script>alert(1)</script>")
    html = page_text(client)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_deleted_admins_are_marked_and_can_be_filtered(app, client, admin_id):
    add_entry(app, "olduser", details="made before leaving")
    html = page_text(client, "/admin/audit?admin=olduser")
    assert "made before leaving" in html
    assert "(deleted account)" in html


def test_log_is_read_only(app, client, admin_id):
    add_entry(app)
    assert client.post("/admin/audit").status_code == 405
    with app.app_context():
        assert query("SELECT COUNT(*) AS n FROM admin_audit_log", one=True)["n"] == 1


def test_customers_and_visitors_cannot_read_the_log(app, client):
    add_entry(app, details="secret change")
    assert client.get("/admin/audit").status_code == 302      # visitors go to the login page
    make_user(app, "frank")
    client.post("/auth/login", data={"username": "frank", "password": "Str0ng#Pass"})
    response = client.get("/admin/audit")
    assert response.status_code == 403
    assert "secret change" not in response.get_data(as_text=True)


def test_every_logged_target_can_be_filtered():
    """Each kind of target that admin.py logs must be in the filter list."""
    import re
    from pathlib import Path

    from audit import TARGET_TYPES

    source = (Path(__file__).parent.parent / "admin.py").read_text(encoding="utf-8")
    logged = set(re.findall(r'record_admin_action\([^)]*?"[a-z_]+", "([a-z]+)"', source))
    assert logged == set(TARGET_TYPES)
