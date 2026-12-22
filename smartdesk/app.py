"""SmartDesk: IT help desk practice app (all data is fictional)."""
import hashlib, html, os, sqlite3
from datetime import datetime, timedelta
from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

DB = os.getenv("SMARTDESK_DB", "smartdesk.db")
SLA_MINUTES = 30
RULES = {  # category: (priority, keywords)
    "Account Lockout": ("P1", ["locked", "lockout"]),
    "Password Reset": ("P1", ["password"]),
    "Recovery Key": ("P1", ["recovery key", "filevault", "bitlocker"]),
    "Network": ("P2", ["wifi", "wi-fi", "vpn", "internet"]),
    "Access Request": ("P3", ["access", "permission"]),
}
ACCOUNT_CHANGES = {"Account Lockout", "Password Reset", "Recovery Key"}
app = FastAPI(title="SmartDesk")

def hashed(text):
    return hashlib.sha256(text.strip().lower().encode()).hexdigest()

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(emp_id TEXT PRIMARY KEY, answer TEXT);
    CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY, emp_id TEXT, issue TEXT,
      category TEXT, priority TEXT, status TEXT DEFAULT 'Open', verified INTEGER DEFAULT 0,
      created TEXT, due TEXT, notes TEXT DEFAULT '');
    """)
    # Demo users; answer to "first school?" is shown in the README
    con.execute("INSERT OR IGNORE INTO users VALUES('E101',?)", (hashed("greenwood"),))
    con.execute("INSERT OR IGNORE INTO users VALUES('E102',?)", (hashed("lotus"),))
    con.commit()
    return con

def triage(issue):
    text = issue.lower()
    for category, (priority, words) in RULES.items():
        if any(w in text for w in words):
            return category, priority
    return "Other", "P3"

def get_ticket(con, tid):
    row = con.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone()
    if not row:
        raise HTTPException(404, "Ticket not found")
    return row

@app.post("/tickets")
def create(emp_id: str = Form(), issue: str = Form()):
    category, priority = triage(issue)
    now = datetime.now()
    con = db()
    con.execute("INSERT INTO tickets(emp_id,issue,category,priority,created,due) VALUES(?,?,?,?,?,?)",
                (emp_id, issue, category, priority, now.isoformat(),
                 (now + timedelta(minutes=SLA_MINUTES)).isoformat()))
    con.commit()
    return RedirectResponse("/", 303)

@app.post("/tickets/{tid}/verify")
def verify(tid: int, answer: str = Form()):
    con = db()
    t = get_ticket(con, tid)
    user = con.execute("SELECT answer FROM users WHERE emp_id=?", (t["emp_id"],)).fetchone()
    if not user or user["answer"] != hashed(answer):
        raise HTTPException(403, "Identity check failed")
    con.execute("UPDATE tickets SET verified=1 WHERE id=?", (tid,))
    con.commit()
    return RedirectResponse("/", 303)

@app.post("/tickets/{tid}/update")
def update(tid: int, status: str = Form(), notes: str = Form("")):
    if status not in ("Open", "Resolved", "Escalated"):
        raise HTTPException(400, "Invalid status")
    con = db()
    t = get_ticket(con, tid)
    if status == "Resolved" and t["category"] in ACCOUNT_CHANGES and not t["verified"]:
        raise HTTPException(403, "Verify the caller before changing the account")
    con.execute("UPDATE tickets SET status=?, notes=? WHERE id=?", (status, notes, tid))
    con.commit()
    return RedirectResponse("/", 303)

@app.get("/", response_class=HTMLResponse)
def dashboard():
    con = db()
    e = html.escape
    rows = ""
    for t in con.execute("SELECT * FROM tickets ORDER BY status!='Open', priority, created"):
        late = t["status"] == "Open" and datetime.now().isoformat() > t["due"]
        options = "".join(f"<option{' selected' if s == t['status'] else ''}>{s}</option>"
                          for s in ("Open", "Resolved", "Escalated"))
        check = "Verified" if t["verified"] else (
            f"<form method=post action=/tickets/{t['id']}/verify>"
            "<input name=answer placeholder='First school?' required><button>Verify</button></form>")
        rows += (f"<tr class='{'late' if late else ''}'><td>{t['id']}</td><td>{e(t['emp_id'])}</td>"
                 f"<td>{e(t['issue'])}</td><td>{t['category']}</td><td>{t['priority']}</td>"
                 f"<td>{t['due'][11:16]}{' OVERDUE' if late else ''}</td><td>{check}</td>"
                 f"<td><form method=post action=/tickets/{t['id']}/update><select name=status>{options}</select>"
                 f"<input name=notes value='{e(t['notes'], quote=True)}' placeholder=Notes><button>Save</button></form></td></tr>")
    repeats = "".join(f"<li>{r['category']}: {r['n']} tickets, review for automation</li>" for r in con.execute(
        "SELECT category, COUNT(*) n FROM tickets GROUP BY category HAVING n>=3 ORDER BY n DESC"))
    return f"""<!doctype html><title>SmartDesk</title>
<style>body{{font-family:sans-serif;margin:24px}}table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #ccc;padding:6px;text-align:left}}.late{{background:#fdd}}</style>
<h1>SmartDesk</h1><form method=post action=/tickets>
<input name=emp_id placeholder='Employee ID' required><input name=issue size=50 placeholder='Describe the issue' required>
<button>Create ticket</button></form>
<h3>Recurring issues</h3><ul>{repeats or '<li>None yet</li>'}</ul>
<table><tr><th>#<th>Employee<th>Issue<th>Category<th>Priority<th>Due<th>Identity<th>Status and notes</tr>{rows}</table>"""
