"""Tests for the extra security headers, robots.txt and security.txt."""


def test_permissions_policy_turns_off_unused_browser_features(client):
    policy = client.get("/").headers["Permissions-Policy"]
    for feature in ("camera=()", "microphone=()", "geolocation=()", "payment=()"):
        assert feature in policy


def test_no_hsts_over_plain_http(client):
    # Sending HSTS on http:// would be ignored at best and lock out a local test site at worst
    assert "Strict-Transport-Security" not in client.get("/").headers


def test_hsts_sent_over_https(client):
    response = client.get("/", base_url="https://localhost")
    assert response.headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"


def test_headers_are_on_error_pages_too(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert "Permissions-Policy" in response.headers
    assert response.headers["X-Frame-Options"] == "DENY"


def test_robots_txt_hides_private_pages_from_search_engines(client):
    response = client.get("/robots.txt")
    assert response.status_code == 200
    assert response.mimetype == "text/plain"
    text = response.get_data(as_text=True)
    assert "User-agent: *" in text
    for path in ("/admin/", "/account/", "/cart", "/checkout", "/orders"):
        assert f"Disallow: {path}" in text


def test_admin_is_still_protected_even_though_robots_txt_names_it(client):
    # robots.txt is public, so it must never be the only thing guarding a page
    response = client.get("/admin/")
    assert response.status_code in (302, 403)


def test_security_txt_has_the_required_fields(app, client):
    response = client.get("/.well-known/security.txt")
    assert response.status_code == 200
    assert response.mimetype == "text/plain"
    text = response.get_data(as_text=True)
    assert f"Contact: {app.config['SECURITY_CONTACT']}" in text
    assert "Expires: 2027-12-31T23:59:59.000Z" in text
    assert "Canonical: http://localhost/.well-known/security.txt" in text
