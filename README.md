# Sundstrup Superstars – familiens træningslog

Mobilside, hvor familien vælger navn, registrerer dagens træning og ser overblik og rangliste.
Serveren er Python/Flask med en SQLite-database og kører på din Linux-maskine bag en Cloudflare Tunnel.

## Installation

### 1. Appen

```bash
sudo mkdir -p /opt/family-fitness && sudo chown $USER /opt/family-fitness
unzip family-fitness.zip -d /opt && cd /opt/family-fitness
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env && nano .env        # vælg ADMIN_KODE
.venv/bin/python app.py                  # test på http://localhost:8080
```

Databasen `data/superstars.db` oprettes ved første start med de første navne og planer.

### 2. Fast tjeneste

```bash
sed -i "s/BRUGER/$USER/" deploy/family-fitness.service
sudo cp deploy/family-fitness.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now family-fitness
```

### 3. Cloudflare Tunnel

`xn--p-ml-qoac.dk` er på-mål.dk i punycode. Underdomænet `familie` er et forslag.

```bash
cloudflared tunnel login
cloudflared tunnel create family-fitness
cloudflared tunnel route dns family-fitness familie.xn--p-ml-qoac.dk
# ret BRUGER og TUNNEL-ID i deploy/cloudflared-config.yml
sudo mkdir -p /etc/cloudflared && sudo cp deploy/cloudflared-config.yml /etc/cloudflared/config.yml
sudo cloudflared service install
```

Siden ligger derefter på https://familie.på-mål.dk

### 4. Backup

```bash
crontab -e
# tilføj linjen:
0 3 * * * cd /opt/family-fitness && .venv/bin/python backup.py
```

Kopierne lægges i `data/backup/`, og de seneste 30 beholdes. De ligger på samme disk, så kopiér dem videre, hvis de skal overleve en diskfejl.

## Administration

Linket Administration står nederst på forsiden (`/#admin`). Koden er `ADMIN_KODE` fra `.env`; er den tom, er siden åben for alle med linket. Telefonen husker koden.

- Personer: tilføj, omdøb og slet. Sletning fjerner også personens plan og træningslog.
- Planer: aktivitet, gange om ugen, beskrivelse og link. Omdøbes en aktivitet, følger historikken med.
- Træningslog: slet registreringer, og tilføj registreringer tilbage i tid.
- Eksport: hele loggen som CSV med semikolon, så den åbner direkte i dansk Excel.

## Sådan virker det

- **Cache først:** En service worker gemmer siden på telefonen. Den åbner fra cachen, henter serverens udgave i baggrunden og genindlæser selv, hvis den er ny. De sidst hentede tal vises, indtil friske tal er hentet.
- **Uden net:** registreringer gemmes på telefonen og sendes automatisk, når der er net igen. De må højst være 7 dage gamle, når de sendes.
- **Én registrering pr. aktivitet pr. dag.** Den kan fortrydes samme dag på forsiden. Administration kræver net.
- **Næste gang** = sidste træning + 7/gange om ugen, rundet ned (3 gange giver hver 2. dag, 2 gange hver 3. dag).
- **Point** = gennemførte planlagte træninger i ugen delt med ugens plan. Ekstra træning tæller ikke over 100 %.
- **Opdatering:** læg nye filer i `/opt/family-fitness` (ikke `data/`) og kør `sudo systemctl restart family-fitness`.

## Tabeller

| Tabel | Kolonner |
|---|---|
| personer | id, navn |
| plan | id, person_id, aktivitet, gange, beskrivelse, link |
| log | id, dato, person_id, aktivitet, registreret_af, tidspunkt, varighed_min, note |
