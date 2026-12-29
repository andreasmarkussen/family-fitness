# Sundstrup Superstars – arkitektur

Version 1.2, 29. december 2026. Tekniske beslutninger og deres begrundelse. Funktionel beskrivelse står i `PRD.md`, installation i `README.md`.

## Overblik

```
Telefon (iPhone/Android)
  index.html: al UI og beregning, service worker, localStorage
        |  HTTPS, JSON
Cloudflare (DNS + Tunnel)   familie.på-mål.dk
        |  cloudflared, udgående forbindelse
Linux i WSL
  Produktion  /opt/family-fitness     gunicorn 0.0.0.0:8787    ->  Flask (app.py)  ->  SQLite (data/superstars.db)
              systemd: family-fitness.service, bruger www-data   cron: backup.py
  Udvikling   ~/gh/family-fitness     Flask 127.0.0.1:8786     ->  egen SQLite-fil
              ops/deploy.py kopierer herfra til produktion
```

Tunnelen `family-fitness` peger på `localhost:8787`. Produktion lytter på alle adresser, så den kan også nås direkte fra Windows-maskinen og, afhængigt af WSL's netværksopsætning, fra lokalnettet.

## Beslutninger

### 1. SQLite som database

**Valg:** Én SQLite-fil på serveren, i WAL-tilstand med fremmednøgler slået til.
**Begrundelse:** Ca. 15 brugere og få skrivninger om dagen. Ingen ekstern afhængighed, ingen opsætning, svar på millisekunder.
**Fravalgt:** Google Sheet. Det krævede service account, gav 1-2 sekunders svartid og var kun attraktivt som admin-flade. Den rolle har administrationssiden overtaget.
**Konsekvens:** Data kan ikke rettes i et regneark. Erstatning: administrationssiden, CSV-eksport og eventuelt sqlite-web lokalt.

### 2. Flask og gunicorn

**Valg:** Flask-app i én fil, kørt af gunicorn med 1 worker og 4 tråde. Adresse og port kommer fra `HOST` og `PORT` i mappens `.env`.
**Begrundelse:** Mindst mulig kode og drift. Én proces passer til SQLite og til belastningen.
**Konsekvens:** Hver forespørgsel åbner sin egen databaseforbindelse. Skalerer ikke ud over én maskine, hvilket ikke er et behov.

### 3. Én HTML-fil uden byggetrin

**Valg:** `static/index.html` indeholder al HTML, CSS og JavaScript. Ingen frameworks, ingen npm.
**Begrundelse:** Hele appens skal kan caches som én fil, og en ny version opdages ved at sammenligne én fil. Ingenting skal bygges ved deployment.
**Fravalgt:** HTMX med serverrenderet HTML. Det passer dårligt til krav om start fra cache, fordi visningen så afhænger af serveren.
**Konsekvens:** Filen er på ca. 800 linjer. Administration er en visning i samme fil bag `#admin`.

### 4. Cache først, opdatering i baggrunden

**Valg:** En service worker (`sw.js`) svarer fra cache og henter samtidig serverens udgave. Er `index.html` ændret, gemmes den nye og siden genindlæses selv, dog ikke mens en dialog er åben eller en registrering er undervejs. Data caches særskilt i `localStorage` og vises straks ved start, hvorefter friske data hentes.
**Begrundelse:** Kravet var, at appen starter fra cache og opdateres, når serveren har en nyere version.
**Konsekvens:** Ingen versionsnumre at vedligeholde for siden. Cachenavnet i `sw.js` (`family-fitness-v3`) skal kun hæves, hvis listen af cachede filer ændres. `index.html` og `sw.js` sendes med `Cache-Control: no-cache`.

### 5. Klienten beregner overblik og point

**Valg:** Serveren sender rå data: personer, planer og de seneste 120 dages log. "Sidst", "næste gang", ugeprikker og rangliste beregnes i browseren.
**Begrundelse:** Visningen kan tegnes fra cachede data uden server, og reglerne ligger ét sted.
**Konsekvens:** Reglerne findes kun i JavaScript (`nextFor`, `scoreFor`). En træning ældre end 120 dage vises som "ikke endnu". Datamængden er lille: 15 personer giver få tusinde rækker om året.

### 6. Ingen login, fælles kode til administration

**Valg:** Det valgte navn gemmes i `localStorage`. Administrationens API kræver headeren `X-Admin-Kode`, som sammenlignes med `ADMIN_KODE` fra `.env`. Er den tom, er administrationen åben.
**Begrundelse:** Login er en barriere for de ældste, og linket deles kun i familien.
**Konsekvens:** Alle med linket kan læse alt og registrere for alle. Koden ligger i klartekst i `.env` og i telefonens `localStorage`. CSV-eksporten er et almindeligt link og sender koden som `?kode=`, så den kan stå i serverlog og browserhistorik. Siden har `noindex` og `robots.txt` med Disallow. Fordi produktion lytter på alle adresser, gælder det samme for alle, der kan nå maskinen på lokalnettet, uden om Cloudflare.

### 7. Kø i telefonen til registreringer

**Valg:** Hvert tryk (registrér eller fortryd) lægges i en kø i `localStorage` (`pm.queue`) og sendes straks, ét ad gangen i rækkefølge. Det viste er altid serverens tilstand plus køen (`merged`). Køen tømmes igen ved start, når siden bliver synlig, ved browserens `online`-hændelse og hvert 30. sekund, mens noget venter.
**Begrundelse:** Kravet var, at data gemmes uden net og sendes næste gang. Én vej for alle tryk, med og uden net, giver mindre kode end to.
**Fejlhåndtering:** Netværksfejl og svar 5xx lader posten blive i køen. Svar 400 betyder, at personen eller planen er ændret, eller at datoen er for gammel; posten kasseres, og brugeren får besked.
**Dubletter og datoskift:** Posten bærer den dato, der blev trykket på. Serveren accepterer datoer fra 7 dage tilbage til 1 dag frem (`MAX_LATE_DAYS`) og indsætter med `INSERT OR IGNORE` mod den unikke nøgle, så en genafsendelse ikke giver dubletter. Et tryk og dets fortrydelse ophæver hinanden i køen, hvis det første endnu ikke er sendt.
**Konsekvens:** Køen findes kun på den ene telefon og forsvinder, hvis browserens data slettes. Alle med linket kan nu registrere op til 7 dage tilbage ved at kalde API'et direkte; det ændrer ikke på adgangsmodellen i beslutning 6. Der bruges ikke Background Sync, fordi iPhone ikke understøtter det; afsendelse sker, når appen er åben.

### 8. Datoer

**Valg:** Telefonen sender sin lokale dato med hver registrering, og den bruges også til visning. Sendes ingen dato, bruger serveren dags dato i Europe/Copenhagen. Datoer gemmes som tekst, `YYYY-MM-DD`.
**Konsekvens:** Dagen følger telefonens ur. En telefon med forkert dato registrerer på forkert dag, inden for vinduet i beslutning 7.

### 9. Loggen peger på aktivitetens navn

**Valg:** `log.aktivitet` er tekst og ikke en nøgle til `plan`.
**Begrundelse:** Fjernes en aktivitet fra en plan, bliver historikken stående. Omdøbes den, opdateres loggen i samme transaktion.
**Konsekvens:** Slettes en person, slettes plan og log med (ON DELETE CASCADE). `UNIQUE (dato, person_id, aktivitet)` håndhæver én registrering pr. dag.

### 10. Hosting via Cloudflare Tunnel

**Valg:** `cloudflared` som egen systemd-tjeneste, DNS-rute til `familie.xn--p-ml-qoac.dk` (punycode for på-mål.dk).
**Begrundelse:** Gratis, HTTPS uden certifikathåndtering, ingen åbne porte hjemme.
**Egen tunnel:** Siden kører på tunnelen `family-fitness` med egen konfiguration (`~/.cloudflared/family-fitness.yml`) og egen tjeneste (`cloudflared-family-fitness`). Maskinens anden tunnel, `cf-dev-tunnel`, bærer udviklingssiderne på portene 81xx og dannes af en generator. De to er bevidst to forskellige metoder med hver sin portserie (87xx og 81xx), så en genstart eller ny generering af udviklingstunnelen ikke rammer familiens app. Prisen er en ekstra `cloudflared`-proces.
**Konsekvens:** Appen er nede, når Windows-maskinen sover, WSL er lukket, eller hjemmenettet er nede. Telefonerne viser da cachede data og gemmer registreringer i køen. systemd skal være slået til i `/etc/wsl.conf`. Det er ikke afprøvet, om tjenesten alene holder WSL kørende.

### 11. Backup

**Valg:** `backup.py` bruger SQLites backup-API, kørt natligt af cron. De seneste 30 kopier beholdes i `data/backup/`.
**Konsekvens:** Kopierne ligger på samme disk som databasen. De beskytter mod fejlsletning, ikke mod diskfejl.

### 12. To miljøer i hver sin mappe

**Valg:** Samme kode kører fra to mapper. Alt, der adskiller dem, står i mappens egen `.env` (`HOST`, `PORT`, `ADMIN_KODE`), og databasen ligger relativt til mappen.

| | Udvikling | Produktion |
|---|---|---|
| Mappe | `~/gh/family-fitness` | `/opt/family-fitness` |
| Adresse | `127.0.0.1:8786` | `0.0.0.0:8787` |
| Proces | Flask i debug-tilstand | gunicorn under systemd |

**Begrundelse:** Ingen miljønavne eller forgreninger i koden. To porte giver to oprindelser i browseren, så service worker, cache og `localStorage` ikke blandes.
**Konsekvens:** `.env` og `data/` er ikke i git og kopieres aldrig ved udrulning. Data flyttes kun i hånden, se README. Der er ingen skemamigrering: tabeller oprettes med `CREATE TABLE IF NOT EXISTS`, så en ændret kolonne kræver en manuel `ALTER TABLE` i begge databaser.

### 13. Udrulning med `ops/deploy.py`

**Valg:** Et script i udviklingsmappen, kun med Pythons standardbibliotek, kopierer til produktion. Det bruger en positivliste: `*.py` i roden, `requirements.txt`, `.env.example` og `static/`. Filer skrives via en midlertidig fil og `os.replace`.
**Begrundelse:** En positivliste kan ikke komme til at kopiere `data/` eller `.env`, og nye moduler i roden kommer med uden at ændre scriptet. `*.md`, `ops/` og `deploy/` hører til udvikling og holdes ude af produktion.
**Forløb:** sammenlign, tag databasekopi, kopiér, fjern forældede filer, installér afhængigheder ved ændrede krav, genstart, tjek `/api/state`. En kopi af de sidst installerede krav gemmes i `.venv/requirements.installed`, så en mislykket installation prøves igen.
**Konsekvens:** Der er ingen tilbagerulning. En fejlslagen udrulning rettes ved at udrulle den forrige version fra git. systemd-enheden og tunnelkonfigurationen kopieres ikke; de installeres i hånden.

### 14. Ejerskab og rettigheder

**Valg:** `/opt/family-fitness` ejes af gruppen `webdevops` med skriveret for gruppen og setgid på mapperne. Tjenesten kører som `www-data` med gruppen `webdevops` og `UMask=0002`.
**Begrundelse:** Alle webudviklere kan udrulle, og tjenesten kan skrive databasen og dens WAL-filer, uanset hvem der sidst udrullede.
**Konsekvens:** `deploy.py` sætter 664 på det, den kopierer. Filer, der kopieres i hånden, f.eks. en database fra udvikling, skal have `chmod 664`, ellers kan tjenesten ikke skrive til dem. `.env` har 660, så koden til administration kun kan læses af gruppen.

## Datamodel

| Tabel | Kolonner | Regler |
|---|---|---|
| `personer` | id, navn | navn er unikt uanset store og små bogstaver |
| `plan` | id, person_id, aktivitet, gange, beskrivelse, link | unik pr. person og aktivitet; gange 1-14; link skal begynde med http(s) |
| `log` | id, dato, person_id, aktivitet, registreret_af, tidspunkt, varighed_min, note | unik pr. dato, person og aktivitet; `varighed_min` og `note` er reserveret til senere |

Databasen oprettes ved første start og fyldes kun med startdata, hvis `personer` er tom.

## API

| Metode og sti | Formål | Kode kræves |
|---|---|---|
| GET `/api/state` | Personer, planer, log for 120 dage, dags dato | Nej |
| POST `/api/log` | Registrér: `navn`, `aktivitet`, `af`, valgfri `dato` (standard i dag) | Nej |
| POST `/api/undo` | Fjern registreringen for samme `dato` | Nej |
| GET `/api/admin/data` | Personer, planer og seneste 100 logrækker med id | Ja |
| POST `/api/admin/person`, `/person/delete` | Opret, omdøb, slet | Ja |
| POST `/api/admin/plan`, `/plan/delete` | Opret, ret, fjern aktivitet | Ja |
| POST `/api/admin/log`, `/log/delete` | Tilføj på valgfri dato (ikke fremtid), slet | Ja |
| GET `/api/admin/export.csv` | Hele loggen, semikolonsepareret med BOM | Ja |

Skrivende kald på forsiden svarer med hele den nye tilstand. Admin-kald svarer med både admin-data og tilstand. Fejl svarer med `{"error": "..."}` og status 400, 403 eller 500.

## Filer

| Fil | Indhold |
|---|---|
| `app.py` | Ruter, validering, admin-kontrol |
| `store.py` | Skema, startdata og alle SQL-kald |
| `backup.py` | Sikkerhedskopi |
| `ops/deploy.py` | Udrulning til produktion; kopieres ikke selv |
| `static/index.html` | Hele klienten, inklusive administration og demo-data til forhåndsvisning |
| `static/sw.js` | Service worker |
| `static/manifest.webmanifest`, ikoner | Tilføj til hjemmeskærm |
| `deploy/` | systemd-enheder til appen og tunnelen samt tunnelens konfiguration; installeres i hånden |
| `.env` | `HOST`, `PORT`, `ADMIN_KODE`, eventuelt `DB_PATH`; én pr. mappe |

## Status og kendte begrænsninger

- **Afprøvet:** API mod SQLite, forsiden og administrationen i en mobilbrowser, admin-kode, service worker-registrering, registrering uden net med genstart fra cache og afsendelse, når nettet er tilbage.
- **`ops/deploy.py`:** afprøvet mod midlertidige mapper (første udrulning, ændring, sletning, databasekopi, prøvekørsel). Genstart, tjek af tjenesten og gruppeskift er ikke afprøvet.
- **Ikke afprøvet:** WSL-netværk, Cloudflare Tunnel, systemd-enheden, rigtige iPhone- og Android-telefoner, opdatering fra en gammel til en ny version på en installeret telefon.
- **Ingen automatiske tests i projektet.** Afprøvningen blev kørt som engangsscripts.
- **Navnesammenligning** uden hensyn til store og små bogstaver virker kun for a-z, ikke for æ, ø og å.
- **Ingen begrænsning på antal kald.** Koden til administration kan gættes ved gentagne forsøg.
- **Regler i klienten:** en ændring af pointreglen kræver ny `index.html`, ikke kun ny server.
- **Én fejltekst for dubletter:** både dobbelt navn og dobbelt aktivitet giver "Navnet findes allerede".