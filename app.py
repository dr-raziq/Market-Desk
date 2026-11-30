import os, re, sqlite3
from datetime import datetime, timezone, timedelta
from functools import wraps
from flask import Flask, jsonify, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import marketdata

load_dotenv()
BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.getenv("DATABASE_PATH", os.path.join(BASE, "marketdesk.db"))
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret-before-deployment")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, symbol TEXT NOT NULL, side TEXT NOT NULL CHECK(side IN ('BUY','SELL')), quantity REAL NOT NULL, price REAL NOT NULL, executed_at TEXT NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS watchlists(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, symbol TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(user_id,symbol), FOREIGN KEY(user_id) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, symbol TEXT NOT NULL, condition TEXT NOT NULL CHECK(condition IN ('ABOVE','BELOW')), target REAL NOT NULL, active INTEGER NOT NULL DEFAULT 1, triggered_at TEXT, created_at TEXT NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id));
        """)
init_db()

def current_user():
    if "user_id" not in session: return None
    with db() as c: return c.execute("SELECT id,username FROM users WHERE id=?", (session["user_id"],)).fetchone()

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not current_user():
            if request.path.startswith("/api/"): return jsonify(error="Please log in to use this feature."), 401
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def valid_symbol(symbol):
    return bool(re.fullmatch(r"[A-Z0-9.^/_-]{1,24}", symbol or ""))

@app.get("/")
def index():
    if not current_user(): return redirect(url_for("login"))
    return render_template("index.html", username=current_user()["username"], refresh_seconds=max(30,int(os.getenv("REFRESH_SECONDS","60"))))

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username=request.form.get("username","").strip()
        password=request.form.get("password","")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username) or len(password)<10:
            flash("Use a 3–32 character username and a password of at least 10 characters.")
        else:
            try:
                with db() as c:
                    c.execute("INSERT INTO users(username,password_hash,created_at) VALUES(?,?,?)",
                              (username,generate_password_hash(password),datetime.now(timezone.utc).isoformat()))
                flash("Account created. Please sign in."); return redirect(url_for("login"))
            except sqlite3.IntegrityError: flash("That username is already taken.")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        username=request.form.get("username","").strip()
        with db() as c: user=c.execute("SELECT * FROM users WHERE username=?",(username,)).fetchone()
        if user and check_password_hash(user["password_hash"],request.form.get("password","")):
            session.clear(); session["user_id"]=user["id"]; return redirect(url_for("index"))
        flash("Invalid username or password.")
    return render_template("auth.html", mode="login")

@app.post("/logout")
def logout():
    session.clear(); return redirect(url_for("login"))

@app.get("/api/health")
def health():
    return jsonify(status="ok", prices_configured=bool(os.getenv("TWELVE_DATA_KEY")), news_configured=bool(os.getenv("MARKETAUX_KEY")), calendar_configured=bool(os.getenv("FINNHUB_API_KEY")))

@app.get("/api/market")
@login_required
def api_market():
    symbol=request.args.get("symbol","EUR/USD").upper()
    interval=request.args.get("interval","15min")
    if not valid_symbol(symbol): return jsonify(error="Invalid instrument symbol."),400
    try:
        result=marketdata.market_snapshot(symbol, os.getenv("TWELVE_DATA_KEY",""), interval,
                                          os.getenv("MARKETAUX_KEY",""))
        result["as_of_utc"]=datetime.now(timezone.utc).isoformat()
        check_alerts(symbol,result.get("price"))
        return jsonify(result)
    except marketdata.ProviderError as e: return jsonify(error=str(e)),502

@app.get("/api/calendar")
@login_required
def api_calendar():
    try: return jsonify(events=marketdata.economic_calendar(os.getenv("FINNHUB_API_KEY","")))
    except marketdata.ProviderError as e: return jsonify(error=str(e)),502

@app.get("/api/portfolio")
@login_required
def portfolio():
    uid=session["user_id"]
    with db() as c:
        rows=c.execute("SELECT symbol,side,quantity,price,executed_at FROM transactions WHERE user_id=? ORDER BY executed_at DESC",(uid,)).fetchall()
    holdings={}
    for r in rows:
        h=holdings.setdefault(r["symbol"],{"symbol":r["symbol"],"quantity":0.0,"cost_basis":0.0})
        signed=r["quantity"] if r["side"]=="BUY" else -r["quantity"]
        h["quantity"]+=signed; h["cost_basis"]+=signed*r["price"]
    return jsonify(holdings=[h for h in holdings.values() if abs(h["quantity"])>1e-10], transactions=[dict(r) for r in rows])

@app.post("/api/transactions")
@login_required
def add_transaction():
    d=request.get_json(silent=True) or {}
    symbol=str(d.get("symbol","")).upper(); side=d.get("side")
    try: qty=float(d.get("quantity")); price=float(d.get("price"))
    except (TypeError,ValueError): return jsonify(error="Quantity and price must be numbers."),400
    if not valid_symbol(symbol) or side not in ("BUY","SELL") or qty<=0 or price<=0:
        return jsonify(error="Provide a valid symbol, BUY/SELL side, and positive quantity and price."),400
    with db() as c:
        if side=="SELL":
            existing=c.execute("SELECT COALESCE(SUM(CASE WHEN side='BUY' THEN quantity ELSE -quantity END),0) q FROM transactions WHERE user_id=? AND symbol=?",(session["user_id"],symbol)).fetchone()["q"]
            if qty>existing: return jsonify(error="Cannot sell more units than the current recorded position."),400
        c.execute("INSERT INTO transactions(user_id,symbol,side,quantity,price,executed_at) VALUES(?,?,?,?,?,?)",
                  (session["user_id"],symbol,side,qty,price,datetime.now(timezone.utc).isoformat()))
    return jsonify(ok=True)

@app.get("/api/watchlist")
@login_required
def get_watchlist():
    with db() as c: rows=c.execute("SELECT symbol FROM watchlists WHERE user_id=? ORDER BY symbol",(session["user_id"],)).fetchall()
    return jsonify(symbols=[r["symbol"] for r in rows])

@app.post("/api/watchlist")
@login_required
def add_watch():
    symbol=str((request.get_json(silent=True) or {}).get("symbol","")).upper()
    if not valid_symbol(symbol): return jsonify(error="Invalid symbol."),400
    with db() as c:
        c.execute("INSERT OR IGNORE INTO watchlists(user_id,symbol,created_at) VALUES(?,?,?)",(session["user_id"],symbol,datetime.now(timezone.utc).isoformat()))
    return jsonify(ok=True)

@app.delete("/api/watchlist/<path:symbol>")
@login_required
def delete_watch(symbol):
    with db() as c: c.execute("DELETE FROM watchlists WHERE user_id=? AND symbol=?",(session["user_id"],symbol.upper()))
    return jsonify(ok=True)

@app.get("/api/alerts")
@login_required
def get_alerts():
    with db() as c: rows=c.execute("SELECT * FROM alerts WHERE user_id=? ORDER BY id DESC",(session["user_id"],)).fetchall()
    return jsonify(alerts=[dict(r) for r in rows])

@app.post("/api/alerts")
@login_required
def add_alert():
    d=request.get_json(silent=True) or {}; symbol=str(d.get("symbol","")).upper(); cond=d.get("condition")
    try: target=float(d.get("target"))
    except (TypeError,ValueError): return jsonify(error="Target must be numeric."),400
    if not valid_symbol(symbol) or cond not in ("ABOVE","BELOW") or target<=0: return jsonify(error="Invalid alert details."),400
    with db() as c:
        c.execute("INSERT INTO alerts(user_id,symbol,condition,target,created_at) VALUES(?,?,?,?,?)",
                  (session["user_id"],symbol,cond,target,datetime.now(timezone.utc).isoformat()))
    return jsonify(ok=True)

@app.delete("/api/alerts/<int:alert_id>")
@login_required
def delete_alert(alert_id):
    with db() as c: c.execute("DELETE FROM alerts WHERE id=? AND user_id=?",(alert_id,session["user_id"]))
    return jsonify(ok=True)

def check_alerts(symbol, price):
    if price is None: return
    with db() as c:
        rows=c.execute("SELECT * FROM alerts WHERE user_id=? AND symbol=? AND active=1",(session["user_id"],symbol)).fetchall()
        for a in rows:
            hit=(a["condition"]=="ABOVE" and price>=a["target"]) or (a["condition"]=="BELOW" and price<=a["target"])
            if hit:
                c.execute("UPDATE alerts SET active=0,triggered_at=? WHERE id=?",(datetime.now(timezone.utc).isoformat(),a["id"]))

if __name__=="__main__":
    app.run(host="127.0.0.1",port=int(os.getenv("PORT","5000")),debug=os.getenv("FLASK_DEBUG","0")=="1")
