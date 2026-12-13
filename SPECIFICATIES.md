# Spelregels en gebruikerslogica

Dit document beschrijft het afgesproken gedrag van de Lindenheuvel Kerstquiz. De
Quizmaster bestuurt de quiz; de tv of laptop toont de gedeelde vraag; deelnemers
antwoorden op hun eigen telefoon.

## Rollen en schermen

- **Tv-scherm:** toont de volledige vraag, media uit de lokale vragenmap, de timer,
  het aantal ontvangen antwoorden en na afloop het goede antwoord, de stemmen per
  antwoordoptie en het tussenklassement. De QR-code staat groot in de lobby en klein
  rechtsboven tijdens het spel. De QR-code is de aanmeldroute; de losse URL blijft
  verborgen op het tv-scherm.
- **Telefoon:** toont bij het aanmelden een lege naam-invoer en vrije portretten.
  Tijdens een meerkeuzevraag toont de telefoon uitsluitend vier grote antwoordknoppen;
  bij een schatvraag toont hij een invoerveld. De volledige vraag blijft op de tv.
- **Quizmaster:** kan het tv-scherm openen, starten, pauzeren, hervatten, doorgaan,
  eerder beëindigen en na afloop een nieuw spel klaarzetten. Het dashboard toont fase,
  vraagnummer, timer en tussenstand. Acties geven een leesbare melding bij fouten.

## Aanmelden en opnieuw verbinden

- Een naam is verplicht en mag niet al door een andere deelnemer worden gebruikt,
  ongeacht hoofdletters. Een portret kan maar door één speler tegelijk worden gekozen.
- Nieuwe deelnemers kunnen zich tijdens een lopend spel niet meer aanmelden.
- Na aanmelden wordt een herstelcode lokaal op de telefoon bewaard. Een paginaverversing
  herstelt de bestaande speler, portret, score en reeds ingestuurde antwoorden zolang de
  quizserver nog draait.
- Spelers die 12 seconden geen contact met de server hebben gehad tellen niet mee bij
  het direct afsluiten van een ronde. De gewone timer blijft de uiterste grens.
- De quizstatus staat tijdens het draaien in het geheugen. Een serverstop of herstart
  wist de deelnemers en scores; de lokale vragenhistorie blijft wel bewaard.

## Antwoorden, timer en punten

- Een antwoord wordt door de server één keer opgeslagen. Na de eerste tik worden alle
  antwoordknoppen direct geblokkeerd en ziet de speler **“Antwoord ontvangen! Wacht op
  de rest…”**. Wisselen of dubbel insturen is niet mogelijk.
- Een antwoord na nul seconden wordt geweigerd. De telefoon toont **“Tijd is om!”**.
- Zodra alle actieve deelnemers hebben geantwoord, stopt de timer direct en opent de
  uitslag. De Quizmaster kan ook pauzeren; de timer staat dan stil.
- Een juist meerkeuzeantwoord levert tussen 500 en 1000 punten op, afhankelijk van de
  resterende tijd. Een fout antwoord levert nul punten op. Bij schatvragen telt zowel
  de afstand tot het juiste antwoord als de snelheid mee; een antwoord buiten de
  ingestelde tolerantie krijgt nul punten.
- Voor de uitslag ziet niemand op de telefoon of het antwoord goed was. Na de ronde
  ziet de speler goed/fout, de punten en de huidige plaats. De tv toont per optie het
  aantal stemmen en markeert het goede antwoord.

## Spelverloop en vragenbank

- De lokale JSON-vragenbank bevat minimaal 80 unieke vragen. De applicatie controleert
  bij het starten of ids, vier unieke antwoordkeuzes, antwoordwaarden en schattoleranties
  geldig zijn.
- Een spel kiest maximaal 20 willekeurige vragen uit de bank, met standaard 45 seconden
  per vraag zodat een quiz met tussenstanden en familiegesprek ongeveer een half uur
  kan vullen. De historie wordt lokaal
  bijgehouden in `data/played_questions.json`, dat niet naar Git wordt opgeslagen.
  Ongebruikte vragen worden eerst gekozen. Als de bank opgebruikt is, begint een nieuwe
  ronde door de bank en worden de vragen uit het direct vorige spel overgeslagen.
- De Quizmaster gaat na elke uitslag handmatig verder met **Volgende vraag**. Pauzeren
  bevriest de klok. **Quiz beëindigen** toont direct de eindstand; reeds ingestuurde
  antwoorden van de actieve vraag tellen mee.
- Na de laatste vraag verschijnt een feestelijk podium met de eerste drie plaatsen.
  **Nieuw spel starten** zet alle scores en antwoorden op nul, laat deelnemers
  aangemeld en klaarstaan, en kiest een nieuwe set vragen.

## Media en bekende beperking

- De startpagina heeft een geanimeerd winterbeeld en een zelfgemaakt kort deuntje.
  Vraagafbeeldingen, lokale video en lokale audio kunnen op het tv-scherm worden
  afgespeeld. Mediabestanden worden bij het starten op aanwezigheid gecontroleerd.
- Een `music_url` wordt op dit moment als vaste link gebruikt. Automatisch opnieuw
  ophalen van Deezer-previewlinks en een reeks kant-en-klare luistervragen zijn nog
  niet ingebouwd. Gebruik voorlopig een lokaal audiobestand of controleer een vaste
  previewlink voor de quiz.

## Test- en wijzigingsafspraken

- Controleer nieuwe spelregels zowel op de tv/Quizmaster-schermen als op een kleine
  telefoonweergave en test fouten, lege invoer, dubbele tikken, time-outs en verversen.
- Behoud duidelijke wacht-, fout-, verbinding- en eindmeldingen. Knoppen zijn alleen
  zichtbaar of actief wanneer de betreffende actie mogelijk is.
- Houd spelregels en scoregedrag in dit bestand bij wanneer de applicatie verandert.
