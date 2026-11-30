def test_health_reports_stub_mode(client):
    assert client.get("/api/health").json() == {"ok": True, "stub": True}


def test_guest_gets_a_long_token(client):
    token = client.post("/api/guest", json={}).json()["token"]
    assert len(token) >= 40


def test_bad_token_is_rejected(client):
    r = client.get("/api/settings", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401


def test_guest_language_is_saved(make_guest):
    g = make_guest("hi-IN")
    assert g.get("/api/settings").json()["language"] == "hi-IN"
