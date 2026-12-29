"""Sundstrup Superstars – familiens træningslog. Flask-server med SQLite."""
import csv
import hmac
import io
import os
import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import Flask, Response, jsonify, request, send_from_directory

from store import Store

from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

ROOT = Path(__file__).parent
TZ = ZoneInfo("Europe/Copenhagen")
LOG_DAYS = 120  # så langt tilbage sender vi loggen til telefonen
MAX_LATE_DAYS = 7  # så gammel må en registrering være, når telefonen sender den efter at have været uden net


def load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


load_env()
ADMIN_KODE = os.environ.get("ADMIN_KODE", "").strip()
app = Flask(__name__, static_folder=str(ROOT / "static"), static_url_path="/static")
store = Store(os.environ.get("DB_PATH") or ROOT / "data" / "superstars.db")


class Bad(Exception):
    """Fejl, som brugeren skal se teksten på."""


def today():
    return datetime.now(TZ).date()


def state():
    s = store.state((today() - timedelta(days=LOG_DAYS)).isoformat())
    s["today"] = today().isoformat()
    s["admin_kode"] = bool(ADMIN_KODE)
    return s


def body():
    return request.get_json(silent=True) or {}


def text(b, key, maxlen, required=True):
    v = str(b.get(key) or "").strip()
    if required and not v:
        raise Bad("Feltet mangler: " + key)
    if len(v) > maxlen:
        raise Bad("Teksten er for lang: " + key)
    return v


def entry(b):
    pid = store.person_id(text(b, "navn", 60))
    akt = text(b, "aktivitet", 60)
    if pid is None:
        raise Bad("Ukendt navn")
    if not store.has_plan(pid, akt):
        raise Bad("Aktiviteten står ikke i personens plan")
    return pid, akt


def entry_date(b):
    """Dagen, trykket hører til. Telefonen sender den med, så en registrering uden net lander på rette dag."""
    if not b.get("dato"):
        return today()
    try:
        d = date.fromisoformat(str(b["dato"]))
    except ValueError:
        raise Bad("Ugyldig dato")
    if not -1 <= (today() - d).days <= MAX_LATE_DAYS:  # -1: telefonen kan være i en tidszone foran
        raise Bad("Datoen er for gammel")
    return d


# ---------- forsiden ----------
@app.get("/api/state")
def api_state():
    return jsonify(state())


@app.post("/api/log")
def api_log():
    b = body()
    pid, akt = entry(b)
    af = text(b, "af", 60, required=False) or b["navn"]
    d = entry_date(b)
    store.add_log(d.isoformat(), pid, akt, af, datetime.now(TZ).strftime("%H:%M") if d == today() else "")
    return jsonify(state())


@app.post("/api/undo")
def api_undo():
    b = body()
    pid, akt = entry(b)
    store.del_log(entry_date(b).isoformat(), pid, akt)
    return jsonify(state())


# ---------- admin ----------
@app.before_request
def guard_admin():
    if request.path.startswith("/api/admin/") and ADMIN_KODE:
        given = request.headers.get("X-Admin-Kode") or request.args.get("kode") or ""
        if not hmac.compare_digest(given.encode(), ADMIN_KODE.encode()):
            return jsonify(error="Forkert kode"), 403


def admin_ok():
    return jsonify(admin=store.admin_data(), state=state())


@app.get("/api/admin/data")
def admin_data():
    return admin_ok()


@app.post("/api/admin/person")
def admin_person():
    b = body()
    store.save_person(b.get("id"), text(b, "navn", 40))
    return admin_ok()


@app.post("/api/admin/person/delete")
def admin_person_delete():
    store.run("DELETE FROM personer WHERE id = ?", (body().get("id"),))  # plan og log følger med
    return admin_ok()


@app.post("/api/admin/plan")
def admin_plan():
    b = body()
    try:
        gange = int(b.get("gange"))
    except (TypeError, ValueError):
        raise Bad("Gange pr. uge skal være et tal")
    if not 1 <= gange <= 14:
        raise Bad("Gange pr. uge skal være mellem 1 og 14")
    link = text(b, "link", 500, required=False)
    if link and not re.match(r"^https?://", link, re.I):
        raise Bad("Linket skal begynde med https://")
    store.save_plan(b.get("id"), b.get("person_id"), text(b, "aktivitet", 40), gange,
                    text(b, "beskrivelse", 500, required=False), link)
    return admin_ok()


@app.post("/api/admin/plan/delete")
def admin_plan_delete():
    store.run("DELETE FROM plan WHERE id = ?", (body().get("id"),))  # loggen bliver stående
    return admin_ok()


@app.post("/api/admin/log")
def admin_log():
    b = body()
    pid, akt = entry(b)
    try:
        d = date.fromisoformat(str(b.get("dato")))
    except ValueError:
        raise Bad("Ugyldig dato")
    if d > today():
        raise Bad("Datoen ligger i fremtiden")
    store.add_log(d.isoformat(), pid, akt, text(b, "af", 60, required=False) or "admin", "")
    return admin_ok()


@app.post("/api/admin/log/delete")
def admin_log_delete():
    store.run("DELETE FROM log WHERE id = ?", (body().get("id"),))
    return admin_ok()


@app.get("/api/admin/export.csv")
def admin_export():
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["Dato", "Navn", "Aktivitet", "RegistreretAf", "Tidspunkt", "Varighed (min)", "Note"])
    for r in store.export_rows():
        w.writerow(["" if v is None else v for v in r.values()])
    return Response("\ufeff" + out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=traeningslog.csv"})


# ---------- fejl og filer ----------
@app.errorhandler(Exception)
def on_error(e):
    if isinstance(e, (Bad, ValueError)):
        return jsonify(error=str(e)), 400
    if isinstance(e, sqlite3.IntegrityError):
        return jsonify(error="Navnet findes allerede"), 400
    code = getattr(e, "code", 500)
    if code == 500:
        app.logger.exception("Fejl")
    return jsonify(error="Serverfejl" if code == 500 else str(e)), code


def _file(name, mimetype=None):
    r = send_from_directory(app.static_folder, name, mimetype=mimetype)
    r.headers["Cache-Control"] = "no-cache"
    return r


@app.get("/")
def index():
    return _file("index.html")


@app.get("/sw.js")
def sw():
    return _file("sw.js", "text/javascript")


@app.get("/manifest.webmanifest")
def manifest():
    return _file("manifest.webmanifest", "application/manifest+json")


@app.get("/robots.txt")
def robots():
    return "User-agent: *\nDisallow: /\n", 200, {"Content-Type": "text/plain"}


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ["PORT"]), debug=True)