"""Datalag: SQLite-fil på serveren."""
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS personer (
  id   INTEGER PRIMARY KEY,
  navn TEXT NOT NULL UNIQUE COLLATE NOCASE
);
CREATE TABLE IF NOT EXISTS plan (
  id          INTEGER PRIMARY KEY,
  person_id   INTEGER NOT NULL REFERENCES personer(id) ON DELETE CASCADE,
  aktivitet   TEXT NOT NULL COLLATE NOCASE,
  gange       INTEGER NOT NULL,
  beskrivelse TEXT NOT NULL DEFAULT '',
  link        TEXT NOT NULL DEFAULT '',
  UNIQUE (person_id, aktivitet)
);
CREATE TABLE IF NOT EXISTS log (
  id             INTEGER PRIMARY KEY,
  dato           TEXT NOT NULL,            -- YYYY-MM-DD
  person_id      INTEGER NOT NULL REFERENCES personer(id) ON DELETE CASCADE,
  aktivitet      TEXT NOT NULL COLLATE NOCASE,
  registreret_af TEXT NOT NULL DEFAULT '',
  tidspunkt      TEXT NOT NULL DEFAULT '',
  varighed_min   INTEGER,                  -- til senere brug
  note           TEXT NOT NULL DEFAULT '',
  UNIQUE (dato, person_id, aktivitet)
);
CREATE INDEX IF NOT EXISTS log_dato ON log (dato);
"""

SEED_PERSONS = ["Ulla", "Mogens", "Kirstine", "Lau", "Mie", "Anne-Mette", "Per", "Flemming"]
SEED_PLAN = [
    ("Ulla", "Kondicykel", 3, ""),
    ("Ulla", "Mobility", 2, "Rolige øvelser for ryg, hofter og skuldre."),
    ("Mogens", "Kondicykel", 3, ""),
    ("Mogens", "Mobility", 2, "Rolige øvelser for ryg, hofter og skuldre."),
    ("Kirstine", "Fitness", 4, ""),
]


class Store:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.db() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript(SCHEMA)
            if c.execute("SELECT COUNT(*) FROM personer").fetchone()[0] == 0:  # helt ny database
                c.executemany("INSERT INTO personer (navn) VALUES (?)", [(n,) for n in SEED_PERSONS])
                c.executemany(
                    "INSERT INTO plan (person_id, aktivitet, gange, beskrivelse) "
                    "SELECT id, ?, ?, ? FROM personer WHERE navn = ?",
                    [(a, g, b, n) for n, a, g, b in SEED_PLAN],
                )

    def db(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        return c

    def q(self, sql, args=()):
        c = self.db()
        try:
            return [dict(r) for r in c.execute(sql, args).fetchall()]
        finally:
            c.close()

    def run(self, sql, args=()):
        c = self.db()
        try:
            with c:
                return c.execute(sql, args).rowcount
        finally:
            c.close()

    # ---- det, forsiden bruger ----
    def state(self, since):
        return {
            "persons": [r["navn"] for r in self.q("SELECT navn FROM personer ORDER BY navn")],
            "plan": self.q(
                "SELECT p.navn, pl.aktivitet, pl.gange, pl.beskrivelse, pl.link "
                "FROM plan pl JOIN personer p ON p.id = pl.person_id ORDER BY pl.id"),
            "log": self.q(
                "SELECT l.dato, p.navn, l.aktivitet FROM log l JOIN personer p ON p.id = l.person_id "
                "WHERE l.dato >= ? ORDER BY l.dato", (since,)),
        }

    def person_id(self, navn):
        r = self.q("SELECT id FROM personer WHERE navn = ?", (navn,))
        return r[0]["id"] if r else None

    def has_plan(self, pid, aktivitet):
        return bool(self.q("SELECT 1 FROM plan WHERE person_id = ? AND aktivitet = ?", (pid, aktivitet)))

    def add_log(self, dato, pid, aktivitet, af, tidspunkt):
        """Højst én registrering pr. aktivitet pr. dag."""
        self.run("INSERT OR IGNORE INTO log (dato, person_id, aktivitet, registreret_af, tidspunkt) "
                 "VALUES (?, ?, ?, ?, ?)", (dato, pid, aktivitet, af, tidspunkt))

    def del_log(self, dato, pid, aktivitet):
        self.run("DELETE FROM log WHERE dato = ? AND person_id = ? AND aktivitet = ?", (dato, pid, aktivitet))

    # ---- admin ----
    def admin_data(self):
        return {
            "persons": self.q("SELECT id, navn FROM personer ORDER BY navn"),
            "plan": self.q("SELECT id, person_id, aktivitet, gange, beskrivelse, link FROM plan ORDER BY id"),
            "log": self.q(
                "SELECT l.id, l.dato, p.navn, l.aktivitet, l.registreret_af AS af, l.tidspunkt "
                "FROM log l JOIN personer p ON p.id = l.person_id ORDER BY l.dato DESC, l.id DESC LIMIT 100"),
        }

    def save_person(self, pid, navn):
        if pid:
            self.run("UPDATE personer SET navn = ? WHERE id = ?", (navn, pid))
        else:
            self.run("INSERT INTO personer (navn) VALUES (?)", (navn,))

    def save_plan(self, plan_id, pid, aktivitet, gange, beskrivelse, link):
        c = self.db()
        try:
            with c:
                if plan_id:
                    old = c.execute("SELECT person_id, aktivitet FROM plan WHERE id = ?", (plan_id,)).fetchone()
                    if not old:
                        raise ValueError("Aktiviteten findes ikke længere")
                    c.execute("UPDATE plan SET aktivitet = ?, gange = ?, beskrivelse = ?, link = ? WHERE id = ?",
                              (aktivitet, gange, beskrivelse, link, plan_id))
                    if old["aktivitet"] != aktivitet:  # nyt navn: tag historikken med
                        c.execute("UPDATE OR IGNORE log SET aktivitet = ? WHERE person_id = ? AND aktivitet = ?",
                                  (aktivitet, old["person_id"], old["aktivitet"]))
                else:
                    c.execute("INSERT INTO plan (person_id, aktivitet, gange, beskrivelse, link) VALUES (?, ?, ?, ?, ?)",
                              (pid, aktivitet, gange, beskrivelse, link))
        finally:
            c.close()

    def export_rows(self):
        return self.q(
            "SELECT l.dato, p.navn, l.aktivitet, l.registreret_af, l.tidspunkt, l.varighed_min, l.note "
            "FROM log l JOIN personer p ON p.id = l.person_id ORDER BY l.dato, l.id")
