# Smart Parking : parking intelligent à reconnaissance de plaques

Prototype de parking automatisé à 3 places. Une voiture qui arrive à l'entrée est détectée, sa plaque est
lue par une caméra et vérifiée dans une base de données sur le PC. Si elle est enregistrée et qu'une place est
libre, la barrière s'ouvre, l'écran LCD indique la place attribuée et des LED guident la voiture jusqu'à elle.
Chaque place détecte elle-même si elle est occupée. La sortie s'ouvre automatiquement.

Un **jumeau numérique 3D** reproduit la maquette en temps réel dans le navigateur (ou sur un téléphone) à partir
des données envoyées par l'ESP32. Toutes les fonctions ajoutées après le câblage (file d'attente, seconde
chance, détection de mauvaise place, passes visiteurs, statistiques, jumeau) sont **logicielles** : aucun fil
en plus.

## Architecture

```
 Caméra (smartphone DroidCam ou webcam)
        │  flux vidéo (Wi-Fi ou USB)
        ▼
┌──────────────────────────────┐    câble USB (série 115200 bauds)    ┌──────────────────────────────┐
│ PC : laptop/plate_server.py  │ ◄──── "PLATE_REQ 5" ──────────────── │ ESP32 : parking_esp32.ino    │
│  • lecture plaque (EasyOCR)  │ ───── "RESULT 5 1 AB123" ──────────► │  • capteurs entrée/sortie    │
│  • base SQLite des plaques   │ ◄──── "TWIN ..." (état complet) ──── │  • capteurs des 3 places     │
│  • tableau de bord :5000     │ ◄──── messages d'état ────────────── │  • 2 barrières (servos)      │
│  • jumeau 3D :5000/twin/     │                                      │  • LCD, buzzer, LED          │
└──────────────┬───────────────┘                                      └──────────────────────────────┘
               │ HTTP (option --lan)
               ▼
   téléphone / tablette : jumeau 3D (plaques masquées)
```

Rôles :
- **ESP32** : temps réel et sécurité physique. Il lit tous les capteurs, choisit la place, pilote les barrières,
  le LCD et les LED. Il fonctionne seul si le PC ne répond pas : après 8 s, il refuse l'entrée
  (« Plaque illisible »). Il envoie aussi son état complet (ligne `TWIN`) pour le jumeau numérique.
- **PC** : il fait uniquement ce que l'ESP32 ne peut pas faire : la lecture de plaque (réseaux de neurones
  YOLOv8 et EasyOCR), la base des plaques autorisées, l'historique et l'affichage. Il répond seulement « enregistrée » (1)
  ou « inconnue » (0).

### Protocole série (une ligne par message)

| Sens | Message | Signification |
|---|---|---|
| ESP32 → PC | `PLATE_REQ <id>` | une voiture est à l'entrée, lire sa plaque (demande n° id) |
| PC → ESP32 | `RESULT <id> 1 <plaque>` | plaque enregistrée (ou passe visiteur valide) : l'ESP32 attribue une place libre et ouvre |
| PC → ESP32 | `RESULT <id> 0 <plaque>` | plaque inconnue ou passe expiré : refus (« Plaque inconnue ») |
| (rien) | pas de réponse en 8 s | refus (« Plaque illisible »), puis une seconde tentative |
| ESP32 → PC | `TWIN <état> <angle entrée> <angle sortie> <buzzer> <voiture entrée> <voiture sortie> <occupées P1P2P3> <réservées P1P2P3> <LED W2W3W4W5> <LCD 1>\|<LCD 2>` | état complet pour le jumeau, à chaque changement et toutes les 2 s |
| ESP32 → PC | `WRONG_SPOT P1 expected P2` | la voiture guidée vers P2 s'est garée en P1 |
| ESP32 → PC | `Spot P2 occupied`, `Plate AB123 accepted -> P2`, ... | messages d'état utilisés par le tableau de bord |
| moniteur série → ESP32 | `OPEN_IN`, `CLOSE_IN`, `OPEN_OUT`, `CLOSE_OUT` | commande manuelle des barrières (tests) |

Exemple : `TWIN OPEN 90 0 0 1 0 010 100 1000 Bienvenue AB123|Votre place: P1`.
L'identifiant `<id>` change à chaque voiture : une réponse en retard pour une voiture déjà partie est ignorée.

### Fonctionnement

1. LCD au repos : « Approchez-vous / Places libres: 2 » (nombre de places libres en direct), ou
   « Parking complet / Revenez bientot ».
2. Voiture à moins de 15 cm du capteur d'entrée : buzzer 3 s, LCD « Lecture plaque », envoi de `PLATE_REQ`.
3. Réponse du PC :
   - plaque enregistrée et place libre : LCD « Bienvenue AB123 / Votre place: P2 », la barrière s'ouvre, la LED
     de P2 clignote en bleu et les LED blanches s'allument en vague jusqu'à celle de P2, qui reste allumée ;
   - plaque inconnue : « Plaque inconnue / Veuillez partir », la barrière reste fermée jusqu'au départ de la
     voiture (pas de nouvelle lecture en boucle) ;
   - plaque enregistrée mais parking complet : « Parking complet / Attente place... ». **File d'attente** : la
     voiture attend et elle est revérifiée dès qu'une place se libère ;
   - pas de réponse en 8 s : « Plaque illisible ». **Seconde chance** : si la voiture reste, une nouvelle
     lecture est lancée après 6 s (2 lectures au maximum).
4. La barrière se referme 6 s après le passage de la voiture.
5. Places : LED bleue = libre, bleue clignotante = réservée (30 s max), verte = occupée.
6. **Mauvaise place** : si la voiture guidée se gare dans une autre place libre, la réservation la suit, le LCD
   affiche « Mauvaise place! / P1 au lieu de P2 » pendant 4 s et le buzzer bipe une fois.
7. Sortie : la barrière de sortie s'ouvre à moins de 6 cm et se referme 6 s après le passage.

## Matériel

| Composant | Qté | Rôle |
|---|---|---|
| ESP32 DevKit 30 broches + carte d'extension (expansion board) | 1 | contrôleur |
| Chargeur USB-C 5 V 2 A | 1 | alimentation de la carte d'extension (servos, capteurs) |
| Capteur ultrason HC-SR04 | 3 | entrée, sortie, place P1 |
| Capteur IR FC-51 | 1 | place P2 |
| Capteur IR Sharp GP2Y0A21 (analogique) | 1 | place P3 |
| Servomoteur | 2 | barrières d'entrée et de sortie |
| Buzzer HW-508 | 1 | signal d'arrivée |
| Écran LCD 1602 I2C (adresse 0x27 ou 0x3F) | 1 | messages à l'entrée |
| LED RVB à cathode commune | 3 | état des places |
| LED blanche | 5 | guidage (W1 entrée, W2 à W4 devant P1 à P3, W5 sortie) |
| Résistances 1 kΩ et 2 kΩ | 3 + 3 | ponts diviseurs ECHO 5 V → 3,3 V |
| Résistances 100 Ω et 220 Ω | 10 + 1 | LED |
| Breadboard, fils | | |
| Smartphone avec DroidCam, ou webcam | 1 | caméra de lecture de plaque |

## Schéma de câblage

Le guide complet, avec la vue de la breadboard trou par trou et un test pour chaque étape, se trouve dans
[arduino_parking/wiring-esp32.html](arduino_parking/wiring-esp32.html). Il faut l'ouvrir dans un navigateur.
Il contient 5 planches :
[alimentation](arduino_parking/esp32-power.svg) ·
[capteurs entrée/sortie](arduino_parking/esp32-gates.svg) ·
[capteurs des places](arduino_parking/esp32-spots.svg) ·
[servos, buzzer, LCD](arduino_parking/esp32-actuators.svg) ·
[LED](arduino_parking/esp32-leds.svg).
Vue de la maquette : [arduino_parking/parking-prototype-u.svg](arduino_parking/parking-prototype-u.svg).

| Élément | Broche ESP32 | Remarque |
|---|---|---|
| TRIG des 3 HC-SR04 | GPIO13 | un seul TRIG partagé (bus en colonne 22) |
| ECHO entrée / sortie / P1 | GPIO34 / GPIO35 / GPIO39 (VN) | chacun via un pont 1 kΩ / 2 kΩ (5 V → 3,3 V) |
| FC-51 (P2) OUT | GPIO32 | alimenté en 3,3 V, LOW = voiture |
| Sharp (P3) signal | GPIO33 | analogique (ADC1), alimenté en 5 V |
| Buzzer | GPIO25 | PWM sur son propre timer |
| Servo entrée / sortie | GPIO18 / GPIO19 | branchés directement sur le connecteur (cavalier JUMP sur 5 V) |
| LCD SDA / SCL | GPIO21 / GPIO22 | connecteur I2C de la carte d'extension |
| LED P1 bleu / vert | GPIO4 / GPIO16 | 100 Ω chacune |
| LED P2 bleu / vert | GPIO17 / GPIO5 | 100 Ω chacune |
| LED P3 bleu / vert | GPIO14 / GPIO26 | 100 Ω chacune |
| LED blanches W2 / W3 / W4 | GPIO23 / GPIO15 / GPIO2 | 100 Ω |
| LED blanche W5 (sortie) | GPIO27 | 100 Ω |
| LED blanche W1 (entrée) | rail 5 V | toujours allumée, 220 Ω |

Les ECHO des HC-SR04 sortent du 5 V et les entrées de l'ESP32 acceptent au plus 3,3 V : le pont diviseur est
obligatoire.

## Installation

### 1. ESP32
1. Arduino IDE : ajouter le gestionnaire de cartes « esp32 » (Espressif), puis choisir la carte **ESP32 Dev Module**.
2. Bibliothèques (gestionnaire de bibliothèques) : **ESP32Servo** et **LiquidCrystal_I2C** (Frank de Brabander).
3. Câbler une planche à la fois et vérifier chacune avec son test ([arduino_parking/tests/](arduino_parking/tests/)) :

   | Étape | Sketch de test | Vérifie |
   |---|---|---|
   | 2 | `test2_gate_sensors` | HC-SR04 entrée et sortie |
   | 3 | `test3_spot_sensors` | capteurs P1, P2, P3 (régler `P3_CAR_MV` ici) |
   | 4 | `test4_servos_buzzer` | barrières, buzzer, LCD |
   | 5 | `test5_leds` | LED RVB et LED blanches |

4. Téléverser [arduino_parking/parking_esp32/parking_esp32.ino](arduino_parking/parking_esp32/parking_esp32.ino).
   Maintenir BOOT pendant « Connecting… » si le téléversement ne démarre pas.

Les seuils se règlent en haut du sketch (valeurs réglées sur la maquette) : `ENTRY_CM` (entrée, 15 cm),
`EXIT_CM` (sortie, 6 cm), `SPOT_CM` (P1, 8 cm), `P3_CAR_MV` (Sharp, 1800 mV), `CLEAR_MS` (fermeture de la
barrière, 6 s), `MAX_CHECKS` (lectures par voiture, 2), angles des barrières, durées.

### 2. PC (Python 3.10 ou plus)
```
pip install pyserial opencv-python easyocr ultralytics
```
Au premier lancement, EasyOCR télécharge son modèle (environ 100 Mo, connexion Internet requise une fois).
`ultralytics` (YOLOv8) n'est nécessaire que pour les plaques tunisiennes (option `--model`, voir Utilisation).

### 3. Jumeau numérique (une seule fois, Node.js requis)
```
cd simulator
npm install
```
Cette commande installe three.js (moteur 3D) dans `simulator/node_modules/`.

## Utilisation

1. Brancher l'ESP32 au PC en USB et **fermer le moniteur série** de l'Arduino IDE : un seul programme peut
   ouvrir le port.
2. Trouver le port :
   ```
   python laptop/plate_server.py --list-ports
   ```
3. Lancer le serveur avec ce port et la caméra :
   ```
   python laptop/plate_server.py --port COM3 --camera http://192.168.0.103:4747/video --model best.pt
   ```
   `--camera` accepte un numéro de webcam (`0`), l'URL de DroidCam affichée sur le téléphone, un fichier image
   ou vidéo, ou `none` (saisie manuelle uniquement).

   `--model` donne le détecteur YOLOv8 entraîné sur les plaques tunisiennes (`best.pt`, non versionné). YOLO
   trouve la plaque, puis EasyOCR lit les deux nombres sur un petit recadrage : « 199 تونس 199 » devient
   `199TU199`. Le mot arabe est reconnu par sa place (un espace d'au moins une hauteur de chiffre entre les deux
   nombres, sur la même ligne), ce qui écarte les dates et le texte autour de la plaque. Une plaque doit être lue
   sur 2 images différentes pour être acceptée. Sans `--model`, EasyOCR lit l'image entière (plaques du type
   `AB123`), ce qui est moins fiable et demande beaucoup plus de mémoire.
4. Ouvrir le tableau de bord : http://localhost:5000. Attendre « OCR : prêt » (10 à 15 s) avant de présenter
   une voiture.

Le tableau de bord affiche l'état de la liaison, de la caméra et de l'OCR, les places P1 à P3 avec la plaque
garée dans chacune, les décisions, les statistiques et le journal série. Si la plaque n'est pas lue, on peut la
taper dans le champ « saisie manuelle » pendant que la voiture attend à l'entrée.

### Jumeau numérique 3D
Ouvrir http://localhost:5000/twin/ (lien « Jumeau 3D » sur le tableau de bord). La maquette 3D suit l'ESP32 en
direct : barrières, LCD, LED, buzzer, voitures déduites des capteurs, plaque de chaque voiture.

| Mode | Contenu |
|---|---|
| **Direct** | état reçu de l'ESP32 toutes les 150 ms ; un badge signale une liaison perdue |
| **Relecture** | rejoue les 10 dernières minutes en accéléré (×4) |
| **Simulation** | rejoue un des 12 scénarios du simulateur sans matériel (utile si la maquette tombe en panne pendant la démo) |

Le panneau latéral recopie le LCD et l'état des places, liste les événements et peut annoncer les décisions à
voix haute (bouton « Voix »). Pour l'ouvrir sur un téléphone du même réseau Wi-Fi :
```
python laptop/plate_server.py --port COM5 --camera 0 --lan
```
puis `http://<IP du PC>:5000/twin/` sur le téléphone. Avec `--lan`, les autres appareils n'accèdent qu'au jumeau,
avec les plaques masquées (`AB•••`) ; le tableau de bord et les commandes restent réservés au PC.

Sans serveur ni matériel : `cd simulator`, `python -m http.server 8770`, puis
http://localhost:8770/twin.html?source=sim&scenario=9.

### Plaques enregistrées et passes visiteurs
Une nouvelle base (`parking.db`) contient trois plaques de démonstration : AB123, CD456, EF789.
Les plaques tunisiennes s'écrivent indifféremment `"199 TU 199"`, `"199 TUN 199"` ou `"199 تونس 199"` (stockées `199TU199`).
```
python laptop/plate_server.py --plates
python laptop/plate_server.py --add "TN 123" Sami
python laptop/plate_server.py --add "VI 001" Visiteur --hours 2
python laptop/plate_server.py --remove AB123
```
`--hours` crée un **passe visiteur** : la plaque est acceptée pendant ce nombre d'heures, puis refusée
automatiquement. On peut aussi ajouter un abonné ou un visiteur et retirer une plaque depuis le tableau de bord.
Les plaques sont stockées sans espaces ni tirets (« TN 123 » devient `TN123`).

### Statistiques
Le tableau de bord (et `/api/stats`) compte, pour la journée, les entrées acceptées, les plaques inconnues, les refus pour parking
complet, les plaques illisibles et les mauvaises places, et donne l'heure la plus chargée et la durée moyenne de
stationnement (mesurée par les capteurs des places).

## Tests

| Test | Commande | Ce qui est vérifié |
|---|---|---|
| Matériel, étape par étape | sketchs de [arduino_parking/tests/](arduino_parking/tests/) | chaque capteur et actionneur séparément |
| Serveur PC sans matériel (39 vérifications) | `python laptop/tests/test_plate_server.py` | un faux ESP32 (même protocole) : plaque connue/inconnue lue par OCR, délai < 8 s, tableau de bord, reconnexion après reset, saisie manuelle, absence de réponse, jumeau (`/api/twin`, historique, fichiers 3D, accès hors dossier refusé), mauvaise place, statistiques, passe visiteur expiré, masquage des plaques, lecture des plaques tunisiennes (nombre / espace / nombre, dates rejetées) |
| Logique du firmware (113 vérifications) | `cd simulator` puis `npm test` | durées du buzzer, du refus, de la fermeture, de la réservation comparées aux constantes du `.ino` ; mauvaise place, file d'attente, seconde chance, une seule lecture pour une plaque inconnue, battement `TWIN` |
| Jumeau numérique (78 vérifications) | inclus dans `npm test` | chaque scénario rejoué à partir des seules lignes `TWIN` : LCD, état, barrières, une voiture par place occupée, aucune voiture bloquée, plaques, mauvaise place dans les 4 directions |
| Simulation 3D | voir [simulator/README.md](simulator/README.md) | 12 scénarios (voiture connue, inconnue, parking complet, PC muet, mauvaise place, file d'attente, seconde chance...) |

## Sécurité et vie privée

- Le tableau de bord n'écoute que sur `127.0.0.1` : il n'est pas accessible depuis le réseau. Avec `--lan`,
  le réseau n'a accès qu'au jumeau 3D, en lecture seule, avec les plaques masquées ; toutes les commandes
  (`POST`) restent réservées au PC lui-même.
- Le serveur de fichiers du jumeau ne sert que le dossier `simulator/` (les chemins `..` sont refusés).
- Le journal des passages et des stationnements est effacé automatiquement au-delà de 30 jours
  (`RETENTION_DAYS`) ; l'historique du jumeau reste en mémoire 15 minutes seulement, il n'est jamais écrit sur disque.
- Les passes visiteurs expirent d'eux-mêmes : une plaque n'est pas autorisée plus longtemps que nécessaire.
- La base `parking.db` (plaques, noms) n'est pas versionnée (`.gitignore`).
- L'ESP32 refuse l'entrée par défaut : pas de réponse, réponse en retard ou plaque illisible gardent la barrière fermée.
- Limites connues : la base SQLite et le flux DroidCam ne sont pas chiffrés, et une photo de plaque
  peut tromper l'OCR. Le rapport détaille ces points.

## Arborescence

```
arduino_parking/
  parking_esp32/       firmware final (ESP32, 3 places)
  tests/               sketchs de test par étape de câblage
  wiring-esp32.html    guide de câblage + simulation interactive
  esp32-*.svg          planches de câblage
laptop/
  plate_server.py      serveur PC : liaison série, OCR, base de plaques, tableau de bord, API du jumeau
  tests/               test du serveur avec un faux ESP32
simulator/
  index.html           simulation 3D fidèle au firmware (vidéos de démonstration)
  twin.html            jumeau numérique (direct, replay, simulation)
  sim/                 portage du firmware, monde 3D, scénarios, modèle du jumeau
  test/                tests du firmware et du jumeau (npm test)
  videos/timelines/    journal de chaque scénario (node timelines.mjs)
smart_parking/         première version (6 places, Wi-Fi)
test_*/                premiers essais de composants
page_tools/            scripts qui génèrent les pages et schémas de câblage
docs/
  Rapport_Smart_Parking.pdf       rapport du projet
  Synthese_Smart_Parking.pdf      document de synthèse (3 pages ; source dans synthese_src/)
  Presentation_Smart_Parking.pdf  diapositives de la soutenance (aussi en .pptx)
  presentation_src/               sources des diapositives (HTML/CSS) et script d'export
  dashboard.png                   tableau de bord pendant les essais (noms floutés)
```

## Rapport, présentation et photos

Le rapport et les diapositives de la soutenance sont dans [docs/](docs/). Photos du montage et vidéo de
démonstration (2 à 3 min) : à ajouter dans `docs/photos/`.
