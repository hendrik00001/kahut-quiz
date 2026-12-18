# Lindenheuvel Kerstquiz — centrale handleiding

Dit is het centrale document voor installatie, gebruik, spelregels, testen, Git en de
projectopzet. `SPECIFICATIES.md`, `install.txt` en `howto.txt` verwijzen voortaan naar
deze handleiding, zodat uitleg niet op meerdere plekken uiteenloopt.

## Inhoud

- [Overzicht en spelregels](#overzicht-en-spelregels)
- [Benodigdheden en installatie](#benodigdheden-en-installatie)
- [Starten en testen](#starten-en-testen)
- [Vragen en configuratie aanpassen](#vragen-en-configuratie-aanpassen)
- [Projectbestanden](#projectbestanden)
- [Routes](#routes)
- [Git en GitHub](#git-en-github)
- [Problemen en beperkingen](#problemen-en-beperkingen)

## Overzicht en spelregels

De Python-webserver draait lokaal op één Mac- of Windows-laptop. Deelnemers gebruiken
Safari, Chrome of een andere mobiele browser op iPhone, iPad of Android. Alle apparaten
moeten op hetzelfde wifi-netwerk zitten. De quiz gebruikt geen Kahoot-account.

### Schermen en rollen

- **Startscherm (`/`)**: de beeldvullende achtergrondafbeelding bevat de titel en
  ondertitel; de ingangen **Quizmaster** en **Tv-scherm** staan onderaan in het midden.
- **Tv-scherm (`/screen`)**: gebruikt dezelfde beeldvullende achtergrond, met de
  QR-code rechtsboven en de deelnemerslijst onderaan. Tijdens de quiz staan de
  volledige vraag en antwoordopties gecentreerd op een leesbare kaart, met instructie,
  afbeelding/video/muziek, timer en antwoordvoortgang. Na een vraag verschijnen het
  juiste antwoord, stemmen per keuze en de uitslag. Aan het einde toont het scherm de
  top drie.
- **Deelnemersscherm (`/join`)**: naam en beschikbaar avatar bij aanmelden; tijdens een
  actieve vraag de volledige vraagtekst en instructie met de antwoordbediening; daarna
  een wachtmelding en na de ronde de uitslag en plaats.
- **Quizmaster (`/quizmaster`)**: pincodebeveiligd dashboard met openen tv-scherm,
  starten, pauzeren/hervatten, volgende vraag, beëindigen, spelers verwijderen en een
  nieuw spel klaarzetten.

### Aanmelden en spelen

- Naam is verplicht, maximaal 24 tekens en niet hoofdlettergevoelig uniek. Een avatar
  kan maar door één deelnemer tegelijk gebruikt worden. Er zijn achttien avatars; als ze
  allemaal bezet zijn, vraag je de quizmaster iemand uit het spel te verwijderen.
- Nieuwe deelnemers melden aan in de lobby of na afloop, niet tijdens een lopende quiz.
- Deelnemers kunnen na een browserverversing terugkomen zolang de server draait. Naam,
  avatar, score en reeds ingestuurde antwoorden worden hersteld.
- De quizmaster ziet deelnemers als verbonden/offline en kan iemand met **×** uit het
  spel halen. Naam en avatar komen dan vrij om opnieuw in te loggen.
- Een antwoord wordt na de eerste tik vergrendeld. De telefoon toont meteen groen
  **Goed!** of rood **Helaas, fout!**; punten en tussenstand verschijnen na de ronde.
- Als alle recent actieve deelnemers hebben geantwoord, stopt de ronde direct; anders
  loopt de timer af. Late antwoorden worden geweigerd.
- De quizmaster kan pauzeren/hervatten. Na de uitslag klikt de quizmaster op
  **Volgende vraag**. **Quiz beëindigen** toont de eindstand en top drie. **Nieuw spel
  starten** reset scores en antwoorden, maar houdt aangemelde deelnemers.
- Meerkeuze: goed antwoord levert op snelheid maximaal 1.000 punten, lineair dalend
  tot 300 vlak voor het einde van de timer; fout antwoord 0. Schat-, locatie- en kaartvragen geven meer punten bij
  een kleinere afwijking. De tv onthult de uitkomst centraal.

### Vraagtypen

| Type | Tv | Telefoon | Puntentelling |
| --- | --- | --- | --- |
| `multiple_choice` | Vraag en vier opties | Vier grote knoppen | Goed antwoord en snelheid |
| `estimate` | Vraag en media | Getal invoeren | Afstand tot het juiste getal |
| `location` | Vraag en vier plaatsen | Vier knoppen | Afstand tussen plaatsen |
| `map_guess` | Vraag en objectfoto | Kaartpin plaatsen | Afstand tot doelcoördinaten |

De vragenbank bevat momenteel 97 vragen, waaronder vijf kaartvragen. Een spel kiest 20 vragen. Een lokale historie
voorkomt herhaling zolang er voldoende ongebruikte vragen over zijn.

## Benodigdheden en installatie

- Python 3.11 of nieuwer (de huidige omgeving heeft Python 3.14.11).
- Visual Studio Code en de Microsoft-extensie Python zijn aanbevolen.
- Git voor lokale versiegeschiedenis; Windows gebruikt Git for Windows, macOS kan Git
  via Xcode Command Line Tools hebben.
- Internet is nodig voor Deezer, de YouTube-intro en de online kaart/foto.

Open de projectmap in VS Code en start een terminal.

### macOS

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp config/settings.example.json config/settings.json
cp config/secrets.example.json config/secrets.json
```

### Windows PowerShell

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
Copy-Item config/settings.example.json config/settings.json
Copy-Item config/secrets.example.json config/secrets.json
```

Vervang in `config/secrets.json` de voorbeeldpincode door een eigen pincode. Pas zo
nodig `config/settings.json` aan. Beide persoonlijke JSON-bestanden zijn uitgesloten
van Git. Projectdependencies zijn Flask en `qrcode[pil]`; `[dev]` voegt Ruff toe.

## Starten en testen

Activeer `.venv` en start vanuit de projectmap:

```sh
python main.py
```

Open het quizmasteradres uit de terminal en meld aan met de ingestelde pincode. Open
het tv-scherm met de knop **Open tv scherm** of `/screen`. Deelnemers scannen de QR-code
op het tv-scherm. Gebruik het wifi-IP van de laptop; `127.0.0.1` werkt alleen op die
laptop. Stel zo nodig `advertise_host` in bij `config/settings.json`. Sta Python toe in
de firewall. Stop de server met `Ctrl+C`.

De ingebouwde Flask-server is bedoeld voor een vertrouwd thuisnetwerk, niet voor
openbaar internet. De verbinding gebruikt HTTP.

### Met Docker

Maak eerst `config/settings.json` en `config/secrets.json` aan op basis van de
voorbeeldbestanden en vervang de voorbeeldpincode. Stel voor gebruik met telefoons
`advertise_host` in `settings.json` in op het LAN-IP-adres van de computer waarop Docker
draait. De pincode en persoonlijke instellingen worden niet in de image opgenomen.

```sh
docker build -t kerstquiz .
docker run --name kerstquiz -p 8000:8000 \
  -v "$PWD/config:/app/config:ro" \
  kerstquiz
```

Open `http://localhost:8000`. De standaardinstellingen in de container gebruiken
poort 8000 en luisteren op alle netwerkinterfaces. Gebruik `docker stop kerstquiz` en
`docker start -ai kerstquiz` om dezelfde container opnieuw te starten; runtimebestanden
zoals de vragenhistorie blijven dan in die container bewaard.

### Met Kubernetes (OrbStack)

Maak eerst de configuratiebronnen aan. `settings.json` moet voor telefoonverbindingen
`advertise_host` op het LAN-IP-adres van de computer met OrbStack hebben staan.

```sh
kubectl create configmap kerstquiz-config \
  --from-file=settings.json=config/settings.json
kubectl create secret generic kerstquiz-secrets \
  --from-file=secrets.json=config/secrets.json
kubectl apply -f k8s.yaml
kubectl get service kerstquiz --watch
```

Open in OrbStack `http://localhost:8000` (poort `8000`). Controleer met
`kubectl get service kerstquiz` de LoadBalancer-status; het toegewezen private
`EXTERNAL-IP` is niet altijd rechtstreeks vanaf de host bereikbaar. De manifest gebruikt
de lokaal gebouwde image `kerstquiz-smoke:latest` en haalt hem niet van een registry.

De Deployment heeft twee replicas zoals gevraagd. De quizstatus staat momenteel alleen
in het geheugen van elk proces; de twee pods delen die status dus niet. Dat kan
deelnemers en quizmaster op verschillende quizstatussen laten uitkomen. Voor een
daadwerkelijke quiz is één replica nodig, tenzij de app eerst gedeelde statusopslag
krijgt.

### Uitrollen met Terraform

Voer vanuit de projectmap uit:

```sh
terraform -chdir=terraform init
terraform -chdir=terraform plan
terraform -chdir=terraform apply
kubectl get service kerstquiz --watch
```

Terraform gebruikt `~/.kube/config` en leest `config/settings.json` en
`config/secrets.json` rechtstreeks in. De lokale Terraform-state bevat de secret en
wordt door `.gitignore` uitgesloten; deel of commit die state niet.

### Uitrollen met Google Cloud Run

`terraform-gcp/main.tf` maakt de Artifact Registry-repository, Secret Manager-secrets,
Cloud Run-serviceaccount en publieke Cloud Run v2-service aan. Cloud Run mount
`kerstquiz-settings` als `settings.json` en `kerstquiz-secrets` als `secrets.json`.
Voeg voor beide secrets een versie toe via de Google Cloud Console: gebruik de inhoud
van `config/settings.json` voor `kerstquiz-settings` en JSON met een nieuwe, unieke
quizpincode (bijvoorbeeld `{"admin_pin":"<eigen-pincode>"}`) voor `kerstquiz-secrets`.
De lokale `config/secrets.json` wordt niet door Terraform of Cloud Build naar Google
Cloud gestuurd.

Initialiseer Terraform en maak eerst de repository en de Secret Manager-secret aan:

```sh
terraform -chdir=terraform-gcp init
terraform -chdir=terraform-gcp apply \
  -target=google_project_service.apis \
  -target=google_artifact_registry_repository.kerstquiz \
  -target=google_secret_manager_secret.settings \
  -target=google_secret_manager_secret.secrets \
  -target=google_service_account.kerstquiz
```

Voeg daarna de twee Secret Manager-versies toe en voer vanuit de projectroot de
image-build uit:

```sh
gcloud builds submit \
  --project=project-b455d5ee-3419-4f87-9a0 \
  --tag=europe-west4-docker.pkg.dev/project-b455d5ee-3419-4f87-9a0/kerstquiz-repo/kerstquiz:latest \
  .
```

Maak de service live met `terraform -chdir=terraform-gcp apply` en lees de URL uit met
`terraform -chdir=terraform-gcp output -raw service_url`. De Cloud Run-service is publiek
toegankelijk en schaalt tot maximaal één instance. De Cloud Run-QR-code gebruikt de
HTTPS-hostnaam van de service. De quizstatus blijft wel vluchtig: een schaal-naar-nul of
herstart van de instance wist de actieve quiz.

### Handmatige testvolgorde

1. Open op laptop `/`, `/quizmaster`, `/screen`; controleer of QR-code verschijnt.
2. Scan met een telefoon. Probeer lege/dubbele naam en een bezet avatar.
3. Meld twee deelnemers aan; start de quiz en controleer tv-vraag versus telefoonkeuzes.
4. Antwoord op beide telefoons; controleer vergrendeling, directe uitslag, punten en
   klassement.
5. Test timer, pauzeren/hervatten, telefoon verversen, speler verwijderen en
   voortijdig beëindigen.
6. Test de kaartvraag met internet en controleer het kaartpunt en de afstand.
7. Start een nieuw spel en controleer dat deelnemers blijven en scores nul zijn.

### Automatische tests, lint en stop punten

Stop eerst de server. Voer uit:

```sh
python -m unittest discover -s tests -v
ruff check .
ruff format --check .
```

Opmaak automatisch toepassen: `ruff format .`. De tests gebruiken een tijdelijke
vragenhistorie en wijzigen de echte spelhistorie niet.

Voor debuggen in VS Code open je `main.py`, klik je links naast een regelnummer voor
een rood stop punt, kies je **Run and Debug → create a launch.json → Python Debugger →
Python File** en druk je op **F5**. Gebruik **Continue**, **Step Over** en **Step Into**.

## Vragen en configuratie aanpassen

Vragen staan in `data/quiz.json`. Iedere vraag heeft een unieke `id`, `type`, `prompt`
en optioneel `category`, `instruction` en `time_limit` (5–300 seconden; standaard 45).
De bank moet minimaal 80 geldige vragen bevatten.

- `multiple_choice`: vier unieke `choices`; `answer` moet exact een keuze zijn.
- `estimate`: numeriek `answer`; optioneel `tolerance` en `points`.
- `location`: vier `choices`, elk met `label`, `latitude`, `longitude`; `answer` is het
  juiste label. Optioneel `maximum_distance_km`.
- `map_guess`: `target` met `latitude`/`longitude`, `map_region` (`world`,
  `north_america`, `south_america`, `europe`, `africa`, `asia` of `oceania`),
  `image_url` op HTTPS, `answer`, `maximum_distance_km` en optioneel
  `correct_radius_km`. Gebruik ook `image_credit` en `image_link` voor bronvermelding.

Optionele media: `image` (in `kerstquiz/static/images`), `video` (in
`kerstquiz/static/videos`), `audio` (in `kerstquiz/static/audio`) en `music_url`.
Muziekvragen kunnen `deezer_query`, `deezer_title` en `deezer_artist` gebruiken. De
server ververst previewlinks bij het opstarten en iedere vier uur; bij een storing
blijft het spel werken.

De intro op het tv-scherm gebruikt [de opgegeven YouTube-video](https://youtu.be/lx79NjzOdz8)
en kiest een willekeurige starttijd bij afspelen/een nieuw spel. De browser kan een tik
op afspelen vereisen. De kaart gebruikt Leaflet via CDN en OpenStreetMap-kaarttegels.
De Vrijheidsbeeldfoto is door Elijah Lubetkin als CC0 gepubliceerd ([bron en licentie](https://commons.wikimedia.org/wiki/File:Statue_of_Liberty-New_York_City.jpg)).
Deze externe diensten vereisen internet; kaartvermelding blijft staan.

Configuratie en runtimegegevens:

- `config/settings.json`: host, poort en eventueel `advertise_host` (laptop-IP).
- `config/secrets.json`: `admin_pin`.
- Kies zelf een niet-voorbeeldpincode. Na vijf onjuiste pogingen vanaf hetzelfde
  apparaat wordt quizmasterlogin een minuut geblokkeerd.
- `data/played_questions.json`: automatisch bijgehouden vraaghistorie, genegeerd door
  Git.
- `logs/info.log` en `logs/error.log`: informatie en fouten.
- Deelnemers, scores en antwoorden zijn alleen in geheugen; serverherstart wist ze.

## Projectbestanden

```text
main.py                         Start logging, Deezer-verversing en webserver
pyproject.toml                  Metadata, Python-versie, dependencies en Ruff
requirements.txt                Installeert het project in bewerkbare vorm
SPECIFICATIES.md                 Korte verwijzing naar deze centrale handleiding
install.txt, howto.txt           Korte verwijzingen naar deze centrale handleiding
config/*example.json            Veilige voorbeeldinstellingen
data/quiz.json                  Quiztitel en alle vragen
kerstquiz/__init__.py            Markeert kerstquiz als Pythonpakket
kerstquiz/app.py                Flask-app bouwen en onderdelen koppelen
kerstquiz/config.py             Config en JSON laden
kerstquiz/deezer.py             Deezer-previewlinks verversen
kerstquiz/logging_setup.py      Console- en bestandslogging
kerstquiz/question_bank.py      Vragen controleren en spel samenstellen
kerstquiz/scoring.py            Antwoordvalidatie en puntenberekening
kerstquiz/state.py              Spelstatus, timer, antwoorden en stand
kerstquiz/routes/common.py      Gedeelde routehelpers, QR en netwerk-IP
kerstquiz/routes/__init__.py     Markeert routes als Pythonpakket
kerstquiz/routes/participants.py Aanmelden, reconnect, status en antwoorden
kerstquiz/routes/screens.py     Tv-scherm, QR en publieke spelstatus
kerstquiz/routes/admin.py       Quizmasterlogin en spelbediening
kerstquiz/templates/home.html   Startscherm
kerstquiz/templates/join.html   Deelnemersscherm
kerstquiz/templates/screen.html Tv-scherm en weergavelogica
kerstquiz/templates/admin.html  Quizmasterdashboard
kerstquiz/static/style.css      Responsive stijlen
kerstquiz/static/avatars/*.svg  leo, noor, oma, opa, pippa, sam, tess en yuki
kerstquiz/static/images/*.svg   colosseum, eiffeltoren, kerstster, maretak en winterheuvel
kerstquiz/static/js/map-question.js Kaartinitialisatie en kaartpin invoer
tests/test_quiz.py              Geautomatiseerde tests
.gitignore                      Sluit geheimen en runtimebestanden uit
```

Houd wijzigingen bij voorkeur in het bijbehorende onderdeel: puntentelling in
`scoring.py`, HTTP-afhandeling in de juiste `routes`-module, layout in de template/CSS,
vragen in JSON en spelgedrag in `state.py`/`question_bank.py`.

## Routes

| Methode en pad | Functie |
| --- | --- |
| `GET /` | Startscherm |
| `GET /join`, `GET /api/avatars` | Deelnemerspagina en beschikbare avatars |
| `POST /api/join`, `POST /api/reconnect` | Aanmelden en herstellen |
| `GET /api/state`, `POST /api/answer` | Deelnemersstatus en antwoord |
| `GET /screen`, `GET /api/join-qr`, `GET /api/screen-state` | Tv-scherm, QR en spelstatus |
| `GET /quizmaster` (`/admin`) | Quizmasterdashboard |
| `POST /api/admin/login`, `GET /api/admin/status` | Quizmastertoegang en dashboardstatus |
| `POST /api/admin/start` | Quiz starten |
| `POST /api/admin/next` | Volgende vraag tonen |
| `POST /api/admin/pause` | Pauzeren of hervatten |
| `POST /api/admin/finish` | Naar eindstand gaan |
| `POST /api/admin/new-game` | Scores resetten en spel klaarzetten |
| `DELETE /api/admin/players/<id>` | Deelnemer verwijderen |

## Git en GitHub

In VS Code gebruik je **Source Control** om wijzigingen te bekijken, stage'en en
committen. Of gebruik vanuit de projectmap:

```sh
git status
git diff
git add README.md SPECIFICATIES.md install.txt howto.txt data kerstquiz tests pyproject.toml requirements.txt
git commit -m "Documenteer kerstquiz centraal"
git log --oneline
```

Controleer de diff en `git status` voor je commit. Voeg nooit `config/secrets.json`,
`config/settings.json`, `.venv`, `logs` of `data/played_questions.json` toe. Om online
te back-uppen maak je op GitHub een lege repository en koppel je die eenmalig:

```sh
git remote add origin https://github.com/hendrik00001/REPOSITORY.git
git branch -M main
git push -u origin main
```

Daarna gebruik je `git push` na een commit. Een private repository is geschikt voor
persoonlijk werk. Deel nooit de private SSH-sleutel of de quizmaster-pincode.

## Problemen en beperkingen

| Probleem | Eerste controle |
| --- | --- |
| `python` niet gevonden | Activeer `.venv`; anders Mac `python3`, Windows `py -3`. |
| Configbestand ontbreekt | Maak `settings.json` en `secrets.json` van de voorbeeldbestanden. |
| QR/telefoon werkt niet | Zelfde wifi, laptop-IP in plaats van `127.0.0.1`, firewall en `advertise_host`. |
| Poort bezet | Stop de andere server of pas `port` in `settings.json` aan. |
| Kaart/foto/video laadt niet | Controleer internet, externe dienst en of video insluiten is toegestaan. |
| Quizmaster-pincode faalt | Controleer `admin_pin`; herstart server na configuratiewijziging. |

**Bekende open functie:** de gewenste piepjes op de telefoons tijdens de laatste tien
seconden zijn nog niet geïmplementeerd. De huidige telefoon geeft geen tijdsignaal. Dit
moet afzonderlijk worden gebouwd en getest op iPhone/iPad en Android. De YouTube-video
kan worden verwijderd, autoplay kan worden geblokkeerd en de eigenaar kan insluiten
uitschakelen. Een herstart wist actieve spelers/scores; er is geen database. De lokale
Flask-server is bedoeld voor een vertrouwd thuisnetwerk, niet voor publiek internet.

Werk deze handleiding en de tests bij als het gedrag of de projectbestanden veranderen.
