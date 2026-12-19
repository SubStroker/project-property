import os, sqlite3, secrets, random, json
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-this-secret")
DB = os.environ.get("DATABASE_PATH", "property.db")
TZ = timezone.utc

TASKS = [
    ("Executive briefing", "Write a concise status report covering your priorities, completed commitments, and next steps.", "text"),
    ("Order and presentation", "Complete one ordinary, safe personal or household organization task. Describe what you completed.", "text"),
    ("Protocol review", "Read your personal boundaries and stop rules. Confirm that they remain accurate, or update them.", "text"),
    ("Reflection memo", "Write 100–150 words about focus, follow-through, and one improvement for tomorrow.", "text"),
    ("Inspection response", "Answer: What is your current priority, what could interrupt it, and what is your plan?", "text"),
    ("Personal admin", "Complete one useful, non-sensitive administrative task and report the result.", "text"),
]

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
          password_hash TEXT NOT NULL, created_at TEXT NOT NULL,
          next_check TEXT, safe_word TEXT DEFAULT 'RED'
        );
        CREATE TABLE IF NOT EXISTS tasks (
          id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, title TEXT NOT NULL,
          instructions TEXT NOT NULL, due_at TEXT NOT NULL, status TEXT DEFAULT 'pending',
          evidence TEXT, verdict TEXT, created_at TEXT NOT NULL,
          FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS settings (
          user_id INTEGER PRIMARY KEY, start_hour INTEGER DEFAULT 9,
          end_hour INTEGER DEFAULT 21, max_daily INTEGER DEFAULT 3,
          inventory TEXT DEFAULT '', boundaries TEXT DEFAULT '',
          FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """)
init_db()

def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if not session.get("uid"):
            return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapper

def now():
    return datetime.now(TZ)

def maybe_schedule(user_id):
    with db() as c:
        u = c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        s = c.execute("SELECT * FROM settings WHERE user_id=?", (user_id,)).fetchone()
        if not u or not s:
            return
        pending = c.execute("SELECT COUNT(*) n FROM tasks WHERE user_id=? AND status='pending'", (user_id,)).fetchone()["n"]
        next_check = datetime.fromisoformat(u["next_check"]) if u["next_check"] else None
        if pending == 0 and (next_check is None or now() >= next_check):
            today = now().date().isoformat()
            count = c.execute("SELECT COUNT(*) n FROM tasks WHERE user_id=? AND substr(created_at,1,10)=?", (user_id,today)).fetchone()["n"]
            if count < int(s["max_daily"]):
                lo, hi = int(s["start_hour"]), int(s["end_hour"])
                current = now()
                # Randomized window, with a minimum 20-minute response period.
                hour = random.randint(max(lo, current.hour), max(max(lo, current.hour), hi))
                minute = random.randint(0,59)
                due = current.replace(hour=hour, minute=minute, second=0, microsecond=0) + timedelta(minutes=30)
                title, instructions, _ = random.choice(TASKS)
                c.execute("INSERT INTO tasks(user_id,title,instructions,due_at,created_at) VALUES(?,?,?,?,?)",
                          (user_id,title,instructions,due.isoformat(),now().isoformat()))
                next_at = now() + timedelta(minutes=random.randint(90,240))
                c.execute("UPDATE users SET next_check=? WHERE id=?", (next_at.isoformat(),user_id))
            else:
                c.execute("UPDATE users SET next_check=? WHERE id=?", ((now()+timedelta(hours=8)).isoformat(),user_id))
        # Expired assignments are marked for review, never trigger real-world harm.
        c.execute("UPDATE tasks SET status='missed', verdict='Deadline passed; review required.' WHERE user_id=? AND status='pending' AND due_at<?",
                  (user_id,now().isoformat()))

def ai_review(evidence, task, boundaries):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key or OpenAI is None:
        return ("Needs manual review", "AI review is not configured. Your submission is saved; no automatic pass/fail decision was made.")
    try:
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=os.environ.get("OPENAI_MODEL","gpt-4.1-mini"),
            temperature=0.2,
            messages=[
                {"role":"system","content":
                 "You are a professional, firm but respectful accountability reviewer in a fictional adult roleplay app. "
                 "Evaluate only whether the written evidence addresses the assigned ordinary task. Do not request intimate images, "
                 "sexual content, proof of nudity, restraint, pain, bodily fluids, or dangerous acts. Never recommend physical punishment, "
                 "deprivation, blackmail, coercion, or escalation. Respect the user's stated boundaries. Return PASS or NEEDS REVIEW "
                 "followed by one brief reason. Be honest about uncertainty."},
                {"role":"user","content":f"Task: {task}\nUser boundaries: {boundaries}\nSubmission: {evidence}"}
            ])
        content = response.choices[0].message.content.strip()
        status = "approved" if content.upper().startswith("PASS") else "review"
        return (status, content[:1200])
    except Exception:
        return ("Needs manual review", "The AI reviewer could not be reached. Your submission is saved for manual review.")

@app.route("/")
def index():
    return redirect(url_for("dashboard") if session.get("uid") else url_for("login"))

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        if len(username) < 3 or len(password) < 12:
            flash("Use a username of at least 3 characters and a password of at least 12 characters.")
        else:
            try:
                with db() as c:
                    cur = c.execute("INSERT INTO users(username,password_hash,created_at) VALUES(?,?,?)",
                                    (username,generate_password_hash(password),now().isoformat()))
                    uid = cur.lastrowid
                    c.execute("INSERT INTO settings(user_id) VALUES(?)",(uid,))
                    c.execute("UPDATE users SET next_check=? WHERE id=?",((now()+timedelta(minutes=2)).isoformat(),uid))
                session["uid"] = uid
                return redirect(url_for("dashboard"))
            except sqlite3.IntegrityError:
                flash("That username is already in use.")
    return render_template("auth.html", mode="Create account")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        with db() as c:
            u = c.execute("SELECT * FROM users WHERE username=?", (request.form.get("username","").strip(),)).fetchone()
        if u and check_password_hash(u["password_hash"],request.form.get("password","")):
            session.clear()
            session["uid"] = u["id"]
            return redirect(url_for("dashboard"))
        flash("Incorrect username or password.")
    return render_template("auth.html", mode="Sign in")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    uid = session["uid"]
    maybe_schedule(uid)
    with db() as c:
        tasks = c.execute("SELECT * FROM tasks WHERE user_id=? ORDER BY created_at DESC LIMIT 20",(uid,)).fetchall()
        settings = c.execute("SELECT * FROM settings WHERE user_id=?",(uid,)).fetchone()
        user = c.execute("SELECT username FROM users WHERE id=?",(uid,)).fetchone()
    return render_template("dashboard.html", tasks=tasks, settings=settings, user=user, now=now())

@app.route("/task/<int:task_id>/submit", methods=["POST"])
@login_required
def submit(task_id):
    evidence = request.form.get("evidence","").strip()
    if not evidence or len(evidence) > 4000:
        flash("Please enter a short written report (maximum 4,000 characters).")
        return redirect(url_for("dashboard"))
    with db() as c:
        task = c.execute("SELECT * FROM tasks WHERE id=? AND user_id=?",(task_id,session["uid"])).fetchone()
        setting = c.execute("SELECT boundaries FROM settings WHERE user_id=?",(session["uid"],)).fetchone()
        if not task or task["status"] != "pending":
            abort(404)
        boundaries = setting["boundaries"] if setting else ""
        status, verdict = ai_review(evidence, task["instructions"], boundaries)
        c.execute("UPDATE tasks SET evidence=?,status=?,verdict=? WHERE id=?",
                  (evidence,status,verdict,task_id))
    flash("Submission saved. " + verdict)
    return redirect(url_for("dashboard"))

@app.route("/settings", methods=["POST"])
@login_required
def save_settings():
    start = max(0,min(23,int(request.form.get("start_hour",9))))
    end = max(start+1,min(23,int(request.form.get("end_hour",21))))
    daily = max(1,min(5,int(request.form.get("max_daily",3))))
    inventory = request.form.get("inventory","")[:1000]
    boundaries = request.form.get("boundaries","")[:2000]
    with db() as c:
        c.execute("UPDATE settings SET start_hour=?,end_hour=?,max_daily=?,inventory=?,boundaries=? WHERE user_id=?",
                  (start,end,daily,inventory,boundaries,session["uid"]))
    flash("Preferences saved.")
    return redirect(url_for("dashboard"))

@app.route("/human-supervisor")
@login_required
def supervisor():
    # Invitation workflow intentionally disabled until secure one-time tokens and role-scoped access are configured.
    return render_template("supervisor.html")

if __name__ == "__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)),debug=False)
