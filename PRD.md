# Sundstrup Superstars – produktbeskrivelse (PRD)

Version 1.1, 29. december 2026. Beskriver appen, som den er bygget nu, og hvad der bevidst er udeladt.

## Formål

Familien vil følge op på og motivere hinanden til at træne, især de ældste. Hver person har sin egen plan, som passer til det, de kan og har lyst til. Appen gør tre ting: den gør det let at registrere dagens træning, den viser den enkelte, hvordan det går, og den viser hele familien, hvem der følger sin plan.

## Hvem bruger den

| Bruger | Behov | Hvad det betyder for appen |
|---|---|---|
| De ældste, f.eks. Ulla og Mogens | Registrere træning uden at skulle huske koder eller finde rundt | Ét tryk pr. træning, store knapper, ingen login |
| Resten af familien, ca. 15 personer i alt | Følge egen plan og se, hvordan de andre klarer sig | Overblik og fælles rangliste på samme side |
| Administratorer (Andreas og hans kone) | Oprette personer og planer og rette fejl i loggen | En administrationsside, der virker på telefon og arbejdscomputer |

Alle bruger mobiltelefon, både iPhone og Android. Linket deles i familiens Facebook-gruppe.

## Principper

1. **Ét tryk er nok.** Den almindelige brug er: åbn siden, tryk på "Jeg har trænet i dag".
2. **Ingen login.** Man vælger sit navn én gang, og telefonen husker det.
3. **Planen er personlig, ranglisten er fair.** Man måles mod sin egen plan, ikke mod de andres mængde.
4. **Alt på én side.** Dagens træning, overblik og rangliste ligger under hinanden.

## Funktioner

### 1. Vælg dit navn

Første gang man åbner siden, vises en liste med alle navne i alfabetisk rækkefølge. Man trykker på sit navn, og telefonen husker valget.

- Knappen "Skift person" øverst åbner listen igen, så flere kan dele en telefon.
- Der er kun én person valgt ad gangen.
- Fjernes en person af en administrator, bliver man bedt om at vælge navn igen.

### 2. Registrér dagens træning

Under "Din træning i dag" vises hver aktivitet i personens plan med:

- aktivitetens navn, f.eks. Kondicykel
- hvor langt man er i ugen, f.eks. "1 af 3 i denne uge", vist med prikker
- en beskrivelse og et link til en video eller vejledning, hvis administratoren har lagt dem ind
- knappen "Jeg har trænet i dag"

Når man trykker, bliver feltet grønt med teksten "Trænet i dag". Man kan fortryde samme dag.

### 3. Registrér for en anden

Knappen "Registrér træning for en anden" åbner navnelisten. Man vælger personen og trykker på aktiviteten. Appen gemmer, hvem der registrerede, så Mogens kan registrere for Ulla, hvis hun har glemt det.

### 4. Overblik

En tabel pr. person viser, hvornår man sidst trænede hver aktivitet, og hvornår det er tid igen:

| Aktivitet | Sidst | Næste gang |
|---|---|---|
| Kondicykel | i går | i morgen |
| Mobility | i forgårs | i morgen |

Er næste gang i dag eller overskredet, står der "i dag" markeret med gult.

### 5. Familien (ranglisten)

Alle personer vises med en procent og en bjælke, sorteret med den højeste øverst. Man kan skifte mellem "Denne uge" og "Sidste uge". 100 % vises som "I mål". Ens eget navn er understreget. Personer uden plan står nederst med teksten "ingen plan endnu".

### 6. Administration

Linket "Administration" står nederst på siden og er låst med en fælles kode, som telefonen husker.

| Område | Hvad man kan |
|---|---|
| Personer | Tilføje, omdøbe og slette. Sletning fjerner også personens plan og træningslog. |
| Planer | Tilføje, rette og fjerne aktiviteter pr. person: navn, gange om ugen, beskrivelse og link. |
| Træningslog | Se de seneste 100 registreringer, slette en registrering og tilføje en registrering tilbage i tid. |
| Eksport | Hente hele loggen som en fil, der åbner i Excel. |

Alt, der sletter, kræver to tryk.

## Regler

| Regel | Sådan fungerer det |
|---|---|
| Uge | Mandag til søndag. |
| Plan | Et antal gange om ugen pr. aktivitet. Der er ingen faste ugedage. |
| Registrering | Højst én pr. aktivitet pr. dag, og kun for den dag, man trykker. Administratorer kan registrere tilbage i tid. |
| Fortryd | Kun dagens registrering, og kun samme dag. Ældre fejl rettes af en administrator. |
| Næste gang | Sidste træning plus et jævnt interval: 3 gange om ugen giver hver 2. dag, 2 gange giver hver 3. dag. Har man aldrig trænet aktiviteten, er næste gang i dag. |
| Point | Antal gennemførte planlagte træninger i ugen delt med ugens plan. Følger man hele planen, får man 100 %. |
| Ekstra træning | Tæller ikke over planen. Fire gange Kondicykel i en uge med plan på tre giver stadig 100 % for den aktivitet. |
| Flere aktiviteter | Tæller samlet. Ulla har 3 + 2 = 5 planlagte træninger; har hun lavet 2, står hun på 40 %. |

## Uden netforbindelse

Siden åbner også uden net og viser de tal, der sidst blev hentet.

Man kan registrere og fortryde uden net. Trykket gemmes på telefonen, feltet bliver grønt med det samme, og en gul besked øverst viser, hvor mange registreringer der venter. De sendes automatisk, næste gang der er net, også hvis appen har været lukket i mellemtiden. Registreringen lander på den dag, man trykkede.

- Indtil en registrering er sendt, kan de andre i familien ikke se den, og den tæller ikke på deres rangliste.
- En registrering, der er mere end 7 dage gammel, når den sendes, bliver afvist.
- Ventende registreringer ligger kun på den ene telefon. Slettes browserens data, er de væk.
- Administration kræver net.

Når en ny version af appen findes, henter telefonen den selv.

## Privatliv og adgang

Appen har ingen adgangskontrol ud over koden til administration. Alle med linket kan se alle navne og al træning og kan registrere træning for alle. Det er et bevidst valg, fordi linket kun deles i familien, og fordi login ville gøre det for besværligt for de ældste.

## Bevidst udeladt i version 1

- Varighed og noter på en træning. Der er gjort plads til dem, så de kan tilføjes senere.
- Påmindelser og beskeder.
- Faste ugedage i planen.
- Personlige mål ud over antal gange om ugen, f.eks. kilometer eller minutter.
- Historik og statistik længere tilbage end sidste uge.

## Åbne spørgsmål

1. **Interval for 2 gange om ugen.** Appen foreslår hver 3. dag. Det oprindelige eksempel viste hver 2. dag for Mobility. Hvad er rigtigt for Ulla og Mogens?
2. **Ranglisten først på ugen.** Mandag står alle på 0 %, og tallet vokser gennem ugen. Skal "Denne uge" i stedet vise, om man er med planen indtil nu?
3. **Skal ekstra træning belønnes?** I dag giver den ikke mere end 100 %.
4. **Personer uden plan.** Skal de vises på ranglisten eller skjules, til de har en plan?
5. **Skal ranglisten have en vinder?** F.eks. en markering af dem, der har ramt 100 % flest uger i træk.
