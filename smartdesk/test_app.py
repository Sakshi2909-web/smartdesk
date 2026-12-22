import os, tempfile
os.environ["SMARTDESK_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
from fastapi.testclient import TestClient
from app import app, triage

c = TestClient(app)

def test_triage():
    assert triage("My account is locked") == ("Account Lockout", "P1")
    assert triage("VPN not working") == ("Network", "P2")
    assert triage("Screen is dim") == ("Other", "P3")

def test_identity_check_required():
    c.post("/tickets", data={"emp_id": "E101", "issue": "forgot password"})
    assert c.post("/tickets/1/update", data={"status": "Resolved"}).status_code == 403
    assert c.post("/tickets/1/verify", data={"answer": "wrong"}).status_code == 403
    assert c.post("/tickets/1/verify", data={"answer": "Greenwood"}).status_code == 200
    assert c.post("/tickets/1/update", data={"status": "Resolved"}).status_code == 200

def test_recurring_and_escaping():
    for _ in range(3):
        c.post("/tickets", data={"emp_id": "<b>x</b>", "issue": "wifi down"})
    page = c.get("/").text
    assert "review for automation" in page and "<b>x</b>" not in page
