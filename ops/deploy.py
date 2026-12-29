#!/usr/bin/env python3
"""Udruller appen fra udviklingsmappen til produktion.

    python3 ops/deploy.py              # kopiér, installér afhængigheder, genstart, tjek
    python3 ops/deploy.py --dry-run    # vis kun, hvad der ville ske
    python3 ops/deploy.py --no-restart # første udrulning, før systemd-tjenesten findes

Kopieres:        *.py i roden, requirements.txt, .env.example og hele static/
Kopieres aldrig: *.md, ops/, deploy/, data/, .env, .venv, .git
Filer, der er fjernet i udviklingsmappen, fjernes også i produktion (kun inden for det, der kopieres).
Scriptet bruger kun Pythons standardbibliotek og skal ikke selv ligge i produktion.
"""
import argparse
import filecmp
import grp
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
ROOT_PATTERNS = ["*.py", "requirements.txt", ".env.example"]
DIRS = ["static"]
SERVICE = "family-fitness"


def managed(root):
    """De filer under root, som udrulningen styrer: {relativ sti: fuld sti}."""
    out = {}
    for pat in ROOT_PATTERNS:
        for p in root.glob(pat):
            if p.is_file():
                out[p.name] = p
    for d in DIRS:
        for p in (root / d).rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".tmp"):
                out[str(p.relative_to(root))] = p
    return {k: v for k, v in out.items() if not k.lower().endswith(".md")}


def install(src, dst, group):
    """Skriver via en midlertidig fil, så den nye fil ejes af den, der udruller, og kan skrives af gruppen."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.copyfile(src, tmp)
    os.chmod(tmp, 0o664)
    if group:
        shutil.chown(tmp, group=group)
    os.replace(tmp, dst)


def backup_db(target):
    db = target / "data" / "superstars.db"
    if not db.exists():
        return
    dst = db.parent / "backup" / f"superstars-{datetime.now():%Y%m%d-%H%M}-deploy.db"
    dst.parent.mkdir(exist_ok=True)
    a, b = sqlite3.connect(db), sqlite3.connect(dst)
    a.backup(b)
    a.close()
    b.close()
    os.chmod(dst, 0o664)
    print("Backup:", dst)


def port_of(target):
    env = target / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("PORT="):
                return line.split("=", 1)[1].strip()
    return "8787"


def healthy(port):
    for _ in range(10):
        time.sleep(1)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/state", timeout=3) as r:
                if r.status == 200:
                    return True
        except OSError:
            pass
    return False


def main():
    ap = argparse.ArgumentParser(description="Udrul family-fitness til produktion")
    ap.add_argument("--target", default="/opt/family-fitness", type=Path)
    ap.add_argument("--group", default="webdevops")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-restart", action="store_true")
    args = ap.parse_args()
    target = args.target.resolve()

    if target == SRC:
        sys.exit("Mål og kilde er samme mappe.")
    if not target.is_dir() or not os.access(target, os.W_OK):
        sys.exit(f"{target} findes ikke eller kan ikke skrives. Se 'Produktion: første opsætning' i README.md.")
    try:
        grp.getgrnam(args.group)
        group = args.group
    except KeyError:
        print(f"Advarsel: gruppen {args.group} findes ikke; filernes gruppe ændres ikke.")
        group = None

    src, old = managed(SRC), managed(target)
    new = sorted(k for k in src if k not in old)
    changed = sorted(k for k in src if k in old and not filecmp.cmp(src[k], old[k], shallow=False))
    removed = sorted(k for k in old if k not in src)
    need_venv = not (target / ".venv" / "bin" / "pip").exists()
    stamp = target / ".venv" / "requirements.installed"   # kopi af de krav, der sidst blev installeret
    reqs = src["requirements.txt"].read_text(encoding="utf-8")
    need_pip = need_venv or not stamp.exists() or stamp.read_text(encoding="utf-8") != reqs

    print(f"Fra  {SRC}\nTil  {target}")
    for label, items in (("Ny", new), ("Ændret", changed), ("Fjernes", removed)):
        for k in items:
            print(f"  {label:8}{k}")
    if need_pip:
        print("  Afhængigheder installeres")
    if not (new or changed or removed or need_pip):
        print("Produktion er allerede opdateret. Intet at gøre.")
        return
    if args.dry_run:
        print("Prøvekørsel: intet er ændret.")
        return
    if not (target / ".env").exists():
        print("Advarsel: der er ingen .env i produktion. Kopiér .env.example til .env, og udfyld den.")

    backup_db(target)
    for k in new + changed:
        install(src[k], target / k, group)
    for k in removed:
        old[k].unlink()

    if need_venv:
        subprocess.run([sys.executable, "-m", "venv", str(target / ".venv")], check=True)
    if need_pip:
        pip = [str(target / ".venv/bin/pip"), "install", "-q", "-r", str(target / "requirements.txt")]
        if subprocess.run(pip).returncode:
            sys.exit("Afhængighederne kunne ikke installeres. Tjenesten er ikke genstartet. Ret fejlen, og kør igen.")
        stamp.write_text(reqs, encoding="utf-8")

    if args.no_restart:
        print("Filerne er udrullet. Tjenesten er ikke genstartet.")
        return
    if subprocess.run(["sudo", "systemctl", "restart", SERVICE]).returncode:
        sys.exit("Genstart mislykkedes. Se: journalctl -u family-fitness -n 50")
    port = port_of(target)
    if healthy(port):
        print(f"Udrullet og kører på port {port}.")
    else:
        sys.exit(f"Tjenesten svarer ikke på port {port}. Se: journalctl -u family-fitness -n 50")


if __name__ == "__main__":
    main()