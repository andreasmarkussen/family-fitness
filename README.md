# Sundstrup Superstars – familiens træningslog

Mobilside, hvor familien vælger navn, registrerer dagens træning og ser overblik og rangliste.
Serveren er Python/Flask med en SQLite-database. Funktioner står i `PRD.md`, tekniske beslutninger i `ARCHITECTURE.md`.

## Miljøer

| | Udvikling | Produktion |
|---|---|---|
| Mappe | `~/gh/family-fitness` | `/opt/family-fitness` |
| Port | 8786 | 8787 |
| Lytter på | `127.0.0.1` | `0.0.0.0` (alle adresser) |
| Start | `.venv/bin/python app.py` | systemd-tjenesten `family-fitness` |
| Database | `data/superstars.db` i mappen | `data/superstars.db` i mappen |
| Indhold | Alt, inklusive `*.md`, `ops/` og `deploy/` | Kun det, `ops/deploy.py` kopierer |

Hver mappe har sin egen `.env` og sin egen database. Ingen af delene kopieres ved udrulning.

```ini
# ~/gh/family-fitness/.env        # /opt/family-fitness/.env
HOST=127.0.0.1                    HOST=0.0.0.0
PORT=8786                         PORT=8787
ADMIN_KODE=...                    ADMIN_KODE=...
```

## Udvikling

```bash
cd ~/gh/family-fitness
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env              # sæt HOST, PORT og ADMIN_KODE som vist ovenfor
.venv/bin/python app.py           # http://localhost:8786
```

Databasen oprettes ved første start med de første navne og planer.

## Produktion: første opsætning

Gøres én gang. Tjenesten kører som brugeren `www-data`, og mappen ejes af gruppen `webdevops`.

```bash
# 1. Gruppe og mappe
sudo groupadd -f webdevops
sudo usermod -aG webdevops $USER
sudo usermod -aG webdevops www-data
sudo mkdir -p /opt/family-fitness/data
sudo chown -R root:webdevops /opt/family-fitness
sudo chmod -R u+rwX,g+rwX,o+rX /opt/family-fitness
sudo find /opt/family-fitness -type d -exec chmod g+s {} +    # nye filer arver gruppen
```

Log ud og ind igen (i WSL: `wsl --shutdown` fra Windows), så gruppemedlemskabet gælder.

```bash
# 2. Konfiguration
cp ~/gh/family-fitness/.env.example /opt/family-fitness/.env
nano /opt/family-fitness/.env     # HOST=0.0.0.0, PORT=8787, ADMIN_KODE
chmod 660 /opt/family-fitness/.env

# 3. Første udrulning: kopierer filer og opretter .venv
cd ~/gh/family-fitness && python3 ops/deploy.py --no-restart

# 4. Tjeneste
sudo cp deploy/family-fitness.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now family-fitness
```

I WSL kræver systemd, at `/etc/wsl.conf` indeholder `[boot]` efterfulgt af `systemd=true`.

## Udrulning

```bash
cd ~/gh/family-fitness
python3 ops/deploy.py --dry-run   # vis, hvad der ville ske
python3 ops/deploy.py             # udrul, genstart og tjek
```

Scriptet gør dette i rækkefølge:

1. Sammenligner de to mapper og viser nye, ændrede og fjernede filer.
2. Tager en kopi af produktionsdatabasen til `data/backup/`.
3. Kopierer `*.py` i roden, `requirements.txt`, `.env.example` og hele `static/`.
4. Fjerner filer i produktion, som er fjernet i udvikling (kun blandt dem, det selv kopierer).
5. Installerer afhængigheder, hvis `requirements.txt` er ændret.
6. Genstarter tjenesten med `sudo systemctl restart family-fitness` og tjekker, at `/api/state` svarer.

Det kopierer aldrig `*.md`, `ops/`, `deploy/`, `data/`, `.env`, `.venv` eller `.git`. Ændres `deploy/family-fitness.service`, skal den kopieres til `/etc/systemd/system/` i hånden.

## Kopiér data mellem miljøerne

Stop udviklingsserveren først i begge tilfælde.

**Produktion til udvikling** (produktion kan køre imens):

```bash
cd /opt/family-fitness && .venv/bin/python backup.py
cp "$(ls -t data/backup/superstars-*.db | head -1)" ~/gh/family-fitness/data/superstars.db
rm -f ~/gh/family-fitness/data/superstars.db-wal ~/gh/family-fitness/data/superstars.db-shm
```

**Udvikling til produktion** (overskriver familiens data; tag en backup først):

```bash
cd /opt/family-fitness && .venv/bin/python backup.py
sudo systemctl stop family-fitness
cp ~/gh/family-fitness/data/superstars.db data/superstars.db
rm -f data/superstars.db-wal data/superstars.db-shm
chmod 664 data/superstars.db
sudo systemctl start family-fitness
```

## Adgang uden for WSL

Produktion lytter på alle adresser, men WSL bestemmer, hvem der kan nå den.

- **Windows-maskinen selv:** http://localhost:8787 virker uden videre.
- **Andre enheder på netværket:** kræver enten spejlet netværk eller en portvideresendelse. Ingen af delene er afprøvet her.

Spejlet netværk (Windows 11) sættes i `%UserProfile%\.wslconfig` og kræver `wsl --shutdown` bagefter:

```ini
[wsl2]
networkingMode=mirrored
```

Portvideresendelse, kørt i PowerShell som administrator. WSL-adressen findes med `hostname -I` i WSL og kan skifte ved genstart:

```powershell
netsh interface portproxy add v4tov4 listenport=8787 listenaddress=0.0.0.0 connectport=8787 connectaddress=<WSL-IP>
New-NetFirewallRule -DisplayName "family-fitness" -Direction Inbound -LocalPort 8787 -Protocol TCP -Action Allow
```

## Cloudflare Tunnel

Siden har sin egen tunnel, `family-fitness`, med egen konfiguration og egen systemd-tjeneste. Den er adskilt fra `cf-dev-tunnel`, som bærer udviklingssiderne på portene 81xx og styres af `generate_cloudflared_config.py`. Denne side bruger portene 87xx og røres ikke af generatoren.

| | family-fitness | Udviklingssiderne |
|---|---|---|
| Tunnel | `family-fitness` | `cf-dev-tunnel` |
| Konfiguration | `~/.cloudflared/family-fitness.yml` | `~/.cloudflared/config.yml` |
| Tjeneste | `cloudflared-family-fitness` | `cloudflared` |
| Porte | 8787 (produktion), 8786 (udvikling) | 81xx |

Opsætning, én gang:

```bash
cloudflared tunnel create family-fitness      # kun hvis tunnelen ikke findes; uden sudo
cp deploy/cloudflared-family-fitness.yml ~/.cloudflared/family-fitness.yml   # ret tunnel-ID, hvis det er et andet
cloudflared tunnel --config ~/.cloudflared/family-fitness.yml ingress validate
cloudflared tunnel route dns family-fitness familie.xn--p-ml-qoac.dk
sudo cp deploy/cloudflared-family-fitness.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now cloudflared-family-fitness
```

Brug ikke `sudo cloudflared service install`; den hører til den eksisterende tjeneste `cloudflared`. `xn--p-ml-qoac.dk` er på-mål.dk i punycode, og siden ligger på https://familie.på-mål.dk

## Backup

```bash
crontab -e
# tilføj linjen:
0 3 * * * cd /opt/family-fitness && .venv/bin/python backup.py
```

Kopierne lægges i `data/backup/`, og de seneste 30 beholdes, inklusive dem, udrulningen tager. De ligger på samme disk, så kopiér dem videre, hvis de skal overleve en diskfejl.

## Administration

Linket Administration står nederst på forsiden (`/#admin`). Koden er `ADMIN_KODE` fra `.env`; er den tom, er siden åben for alle med linket. Telefonen husker koden.

- Personer: tilføj, omdøb og slet. Sletning fjerner også personens plan og træningslog.
- Planer: aktivitet, gange om ugen, beskrivelse og link. Omdøbes en aktivitet, følger historikken med.
- Træningslog: slet registreringer, og tilføj registreringer tilbage i tid.
- Eksport: hele loggen som CSV med semikolon, så den åbner direkte i dansk Excel.

## Sådan virker det

- **Cache først:** En service worker gemmer siden på telefonen. Den åbner fra cachen, henter serverens udgave i baggrunden og genindlæser selv, hvis den er ny.
- **Uden net:** registreringer gemmes på telefonen og sendes automatisk, når der er net igen. De må højst være 7 dage gamle, når de sendes.
- **Én registrering pr. aktivitet pr. dag.** Den kan fortrydes samme dag på forsiden. Administration kræver net.
- **Næste gang** = sidste træning + 7/gange om ugen, rundet ned (3 gange giver hver 2. dag, 2 gange hver 3. dag).
- **Point** = gennemførte planlagte træninger i ugen delt med ugens plan. Ekstra træning tæller ikke over 100 %.