# Spelregels en gebruikerslogica

Dit document beschrijft het afgesproken gedrag van de Lindenheuvel Kerstquiz. De
Quizmaster bestuurt de quiz; de tv of laptop toont de gedeelde vraag; deelnemers
antwoorden op hun eigen telefoon.

## Rollen en schermen

- **Tv-scherm:** toont in de lobby de QR-code en lijst met aangemelde deelnemers.
  Tijdens het spel toont het de volledige vraag, media, timer en antwoordvoortgang.
  De QR-code wordt dan klein rechtsboven gezet. Na afloop verschijnen het juiste
  antwoord, de stemmen per optie, tussenstand en uiteindelijk het podium.
- **Telefoon:** toont bij het aanmelden een lege naam-invoer en vrije avatars. Tijdens
  een meerkeuze- of locatievraag toont hij alleen vier grote antwoordknoppen; bij een
  schatvraag toont hij een invoerveld. De volledige vraag blijft op de tv.
- **Quizmaster:** kan het tv-scherm openen, starten, pauzeren, hervatten, doorgaan,
  eerder beëindigen en na afloop een nieuw spel klaarzetten. Het dashboard toont fase,
  vraagnummer, timer en tussenstand. Acties geven een leesbare melding bij fouten.

## Aanmelden en opnieuw verbinden

- Een naam is verplicht en mag niet al door een andere deelnemer worden gebruikt,
  ongeacht hoofdletters. Een portret kan maar door één speler tegelijk worden gekozen.
- Nieuwe deelnemers kunnen zich tijdens een lopend spel niet aanmelden. Na de
  eindstand kunnen ze wel aanmelden voor het volgende spel. De aanmeldpagina heeft
  een teruglink naar het startscherm.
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
- Een juist antwoord levert tussen 500 en 1000 punten op, afhankelijk van de
  resterende tijd. Een fout meerkeuzeantwoord levert nul punten op. Schatvragen geven
  meer punten naarmate het antwoord dichter bij het juiste getal ligt. Locatievragen
  geven meer punten naarmate de gekozen stad dichter bij de juiste stad ligt.
- Voor de uitslag ziet niemand op de telefoon of het antwoord goed was. Na de ronde
  ziet de speler goed/fout, de punten en de huidige plaats. De tv toont per optie het
  aantal stemmen en markeert het goede antwoord.

## Spelverloop en vragenbank

- De lokale JSON-vragenbank bevat 92 unieke vragen. De applicatie controleert
  bij het starten of ids, vier unieke antwoordkeuzes, antwoordwaarden en schattoleranties
  geldig zijn.
- Een spel kiest 20 vragen uit de bank. De selectie bevat waar beschikbaar een
  locatievraag, schatvraag en luistervraag en spreidt de categorieën. Met standaard 45
  seconden per vraag plus handmatige overgangen is de quiz bedoeld voor ongeveer een
  half uur. De historie wordt lokaal
  bijgehouden in `data/played_questions.json`, dat niet naar Git wordt opgeslagen.
  Ongebruikte vragen worden eerst gekozen. Als de bank opgebruikt is, begint een nieuwe
  ronde door de bank en worden de vragen uit het direct vorige spel overgeslagen.
- De Quizmaster gaat na elke uitslag handmatig verder met **Volgende vraag**. Pauzeren
  bevriest de klok. **Quiz beëindigen** toont direct de eindstand; reeds ingestuurde
  antwoorden van de actieve vraag tellen mee.
- Na de laatste vraag verschijnt een feestelijk podium met de eerste drie plaatsen.
  **Nieuw spel starten** zet alle scores en antwoorden op nul, laat deelnemers
  aangemeld en klaarstaan, en kiest een nieuwe set vragen.

## Media en netwerkafhankelijkheid

- Het tv-scherm heeft een geanimeerd winterbeeld en een zelfgemaakt introdeuntje. De
  Quizmaster klikt eenmalig op de introknop om geluid in de browser toe te staan.
  Vraagafbeeldingen, lokale video en lokale audio kunnen op het tv-scherm worden
  afgespeeld. Mediabestanden worden bij het starten op aanwezigheid gecontroleerd.
- Vier muziekvragen gebruiken Deezer-zoekopdrachten. De server ververst previewlinks
  bij het starten en daarna iedere vier uur op de achtergrond. Dit vraagt internet op
  de quizserver; bij een Deezer-storing blijft de quiz draaien en meldt het tv-scherm
  dat de preview ontbreekt.
- Lokale instellingen staan in `config/settings.json`; de quizmaster-pincode staat
  apart in `config/secrets.json`. Oudere installaties met de pincode in settings
  blijven voorlopig werken.
- De quizstatus staat tijdens het draaien in het geheugen. Een serverstop of herstart
  wist deelnemers en scores; de lokale vragenhistorie blijft bewaard. `logs/info.log`
  en `logs/error.log` bevatten gescheiden informatie- en foutmeldingen.

## Test- en wijzigingsafspraken

- Controleer nieuwe spelregels zowel op de tv/Quizmaster-schermen als op een kleine
  telefoonweergave en test fouten, lege invoer, dubbele tikken, time-outs en verversen.
- Behoud duidelijke wacht-, fout-, verbinding- en eindmeldingen. Knoppen zijn alleen
  zichtbaar of actief wanneer de betreffende actie mogelijk is.
- Houd spelregels en scoregedrag in dit bestand bij wanneer de applicatie verandert.
