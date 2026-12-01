# Weather Web Sensors — XIAO ESP32C3

Branche `esp32-c3` : migration de la station Pico 2 W vers le XIAO ESP32C3 pour
les essais terrain sur alimentation USB, puis le dimensionnement solaire/batterie.

La station conserve le BME680, les mesures vent/pluie, le DS3231, le SSD1306
128×64, la radio HC-12 et le Wi-Fi. Les AHT20, BME280 et DHT22 sont retirés.
Le fonctionnement reste continu, sans mise en veille du microcontrôleur.

**État : implémentation logicielle, validation matérielle C3 à effectuer.**
Le [plan de progression](Plans/migration-esp32-c3.md) distingue les contrôles
logiciels des essais matériels. Les [anciennes instructions Pico](docs/memos/README-pico2-archive.md)
sont archivées ; leur câblage ne s'applique pas au C3. Les fichiers dans
`hardware/` restent des documents de la plateforme précédente.

## Câblage du prototype

Les numéros `GPIO` ci-dessous sont ceux utilisés dans `config.py` ; les repères
`D` correspondent aux inscriptions sur le XIAO **ESP32C3**, pas au S3.

| Fonction | XIAO | GPIO | Raccordement |
|---|---|---|---|
| I2C SDA | D4 | 6 | SDA BME680, DS3231, SSD1306 et INA228 |
| I2C SCL | D5 | 7 | SCL des mêmes modules |
| UART0 TX | D6 | 21 | RXD du HC-12 |
| UART0 RX | D7 | 20 | TXD du HC-12 |
| Girouette analogique | D1 | 3 | Sortie du pont résistif, limitée à 3,3 V |
| Anémomètre | D2 | 4 | Contact vers GND, rappel haut configuré |
| Pluviomètre | D3 | 5 | Contact vers GND, rappel haut configuré |
| Présence AM312 | D10 | 10 | OUT du détecteur, entrée numérique |
| Commande FET OLED | D0 | 2 | Grille du MOSFET P, commande active basse |

D8/GPIO8 et D9/GPIO9 sont laissés libres. D0/GPIO2 est une broche de sélection
au démarrage : le montage proposé impose son état haut au reset. Vérifier les
démarrages et le téléchargement avec l'étage FET connecté.

I2C0 fonctionne initialement à 100 kHz. Adresses attendues : BME680 `0x77`
(ou `0x76`), OLED `0x3C`, DS3231 `0x68`, INA228 `0x40` ; une EEPROM `0x57`
peut être présente sur le module RTC mais n'est pas utilisée par le programme.
Le BME680 doit répondre avec l'identifiant `0x61` ; un BMP280 n'est pas accepté.

Toutes les masses sont communes. Alimenter les périphériques I2C et l'AM312 en
3,3 V si leur module le permet ; maintenir les rappels SDA/SCL au **3,3 V**.
Vérifier ceux du module DS3231, parfois reliés directement à son VCC.
Le HC-12 est alimenté sur le rail adapté à son module, en aval du shunt ;
ses signaux UART doivent être compatibles 3,3 V. Conserver le découplage local
nécessaire à ses émissions. La broche SET n'est pas pilotée par ce logiciel.

### Alimentation de l'écran par MOSFET

Montage proposé, **à valider sur banc avant fonctionnement autonome** :

```text
3V3 ── source MOSFET P
              drain ── VCC SSD1306
GPIO2 ── 330 ohms ── grille
3V3 ── 47 kohms ──── grille
GND ──────────────── GND SSD1306
```

Choisir un MOSFET P dont la conduction est spécifiée à VGS = -2,5 V ou moins,
et vérifier son brochage réel source/drain/grille. Ces résistances sont les
valeurs initiales du prototype. Le rappel externe coupe l'écran pendant le reset.
Le XIAO lit l'AM312 puis commande le FET ; l'AM312 reste alimenté en permanence.
L'écran reste visible 20 secondes après la dernière présence, avec les messages
habituels au démarrage. Il est réinitialisé après chaque remise sous tension.

**Vérifier l'absence de réalimentation par SDA/SCL lorsque VCC OLED est coupé**,
ainsi que le fonctionnement BME680/DS3231/INA228 dans cet état. La coupure du VCC
seule ne garantit pas cette isolation ; si nécessaire, ajouter une isolation
I2C adaptée avant de valider le montage. Pour tester provisoirement l'écran
alimenté en permanence, mettre `SENSORS["display"]["power"]["enabled"] = False`.
La temporisation utilise alors la commande de veille du contrôleur SSD1306.

### INA228 et alimentation USB

Le module commandé porte un shunt `R015` : résistance nominale **0,015 Ω**.
Vérifier le marquage sur le module reçu. Ne pas confondre `VIN`, alimentation
logique, avec `VIN+`/`VIN-`, les côtés du shunt.

```text
USB +5 V ── VIN+ [shunt R015] VIN- ── rail +5 V de toute la station
USB GND ──────────────────────────── GND commun

INA228 VIN   → XIAO 3V3
INA228 GND   → GND commun
INA228 SDA   → D4/GPIO6
INA228 SCL   → D5/GPIO7
INA228 VBUS  → VIN+ (fil ou pont prévu au dos, à vérifier)
INA228 ALRT  → non connecté
```

Le XIAO, le HC-12 et tous les capteurs doivent être alimentés **après le shunt**.
Intercaler la mesure dans le câble USB ou alimenter le rail 5 V du XIAO depuis
la sortie mesurée. Une liaison USB alimentée directement depuis le PC pourrait
contourner le shunt ou créer une seconde source : effectuer le relevé autonome
avec une seule arrivée 5 V. Une connexion de maintenance doit respecter ce trajet.
Les deux connecteurs blancs latéraux servent au bus I2C et à son alimentation
logique ; ils ne transportent pas le courant principal mesuré.

La configuration initiale couvre 2 A et utilise une conversion continue de la
tension et du shunt (1052 µs par canal, moyenne de 16 mesures). Cette plage est
une valeur de calibration, pas une protection contre les surintensités.

## Installation et configuration

1. Installer un firmware **MicroPython pour ESP32C3**, avec console USB utilisable
   indépendamment d'UART0. Vérifier la connexion REPL et `machine.UART(0)` avant
   de connecter le HC-12 ; relever la version exacte du firmware dans le plan.
2. Copier `main.py`, `web_app.py`, `config.py`, `config_wifi.py`, `wlan.py`,
   les dossiers `app/`, `sensors/` et le contenu de `lib/` dans `/lib` sur la carte.
3. Créer sur la carte `wifi_secrets.py` avec `ssid` et `password`. Ce fichier est
   ignoré par Git ; ne pas y copier les identifiants du projet d'essai.
4. Régler `config.py`, démarrer par `main.py`, puis contrôler les journaux.

Le transfert peut utiliser MicroPico ou mpremote. Ne pas synchroniser `hardware/`,
`Plans/`, `docs/` ni les tests hôtes sur la carte. Supprimer sur la carte les anciens
fichiers AHT20/BME280/DHT22 si le transfert ne supprime pas les fichiers obsolètes.
Aucun téléversement ni flashage matériel n'a été effectué par cette migration.

`TRANSPORT_MODE = "hc-12"` conserve la radio à 9600 bauds et le Wi-Fi désactivé
au démarrage ; `"wifi"` active le serveur web et les exports MQTT configurés.
Les profils `test` (acquisition 10 s, agrégation 60 s) et `prod` (60 s, 3600 s)
sont conservés. Une configuration distante enregistrée peut remplacer le profil
initial de `config.py`. Aucune LED utilisateur n'est requise.

L'INA228 est activé dans la configuration mais son absence n'arrête pas la météo :
le programme signale `energy_status = "error"` et retente toutes les 10 secondes.
Pour le désactiver explicitement, régler `SENSORS["ina228"]["enabled"] = False`.

### Calibration de la girouette

Le changement d'ADC impose une calibration. En l'absence de table, la sortie
`wind_dir_raw` est fournie mais `wind_dir_deg` vaut `null` et le cardinal `-`.
Aucune direction arbitraire n'est publiée. Relever `read_u16()` dans chaque
position physique, puis renseigner `SENSORS["wind_dir"]["lookup"]` avec une liste
triée de `(seuil_supérieur, degrés, cardinal)`. Terminer par le seuil 65535.
Déterminer les frontières entre positions à partir des mesures réelles ; conserver
l'atténuation ADC configurée pendant les relevés. Vérifier aussi les valeurs
lorsque le Wi-Fi et le HC-12 sont actifs.

## Heure, radio et interface web

Au démarrage, le DS3231 initialise l'horloge interne. Le stockage de l'heure reste
en UTC ; OLED et page web utilisent Europe/Paris avec changement saisonnier.
Les timestamps transmis restent des secondes Unix malgré l’origine temporelle
2000 du port ESP32 (1970 sur RP2). Les politiques NTP `never`, `always`, `auto` et `pin` sont conservées. En mode
HC-12 sans Wi-Fi, la mise à l'heure peut être envoyée depuis le récepteur.

La radio conserve les lignes JSON terminées par un saut de ligne : `JSON_RAW`
pour les acquisitions et `JSON` pour les agrégations. Les écritures restent
découpées en blocs de 64 octets avec pause de 75 ms. Les topics MQTT conservent
le topic configuré pour les agrégations et son suffixe `/raw` pour les acquisitions.
Le récepteur Raspberry Pi doit être réglé sur le même mode de transmission.

Commandes conservées, avec réponses `ACK` associées au même identifiant :

```text
CMD {"id":"status-1","action":"get_status"}
CMD {"id":"profile-1","action":"set_profile","profile":"prod"}
CMD {"id":"wifi-1","action":"set_wifi","enabled":true,"duration_seconds":900}
CMD {"id":"wifi-2","action":"set_wifi","enabled":false}
CMD {"id":"time-1","action":"set_time","utc":1796122800}
```

La valeur UTC de l'exemple doit être remplacée par l'heure courante. L'activation
Wi-Fi temporaire accepte une durée de 60 à 3600 secondes. La clé historique
`pico_time` est conservée dans la réponse de statut pour le récepteur existant.

Lorsque le Wi-Fi est connecté, ouvrir l'adresse IP affichée dans les journaux.
La page conserve les cartes météo, vent et pluie, le bouton NTP (`/sync-ntp`) et
ajoute le bilan énergétique. L'ancien tableau comparatif des quatre capteurs est
retiré. Consulter la page ne déclenche pas d'acquisition supplémentaire.

Le script autonome `tools/hc12_pico_test.py` conserve son nom et ses messages
`PING_PICO`/`ACK_PICO` pour le récepteur existant, mais utilise maintenant GPIO21/20.
Lancer ce test séparément de l'application avec `tools/hc12_rpi_test.py` côté Pi.
Les outils `udp_receiver.py` et `serial_receiver.py` restent disponibles côté hôte.

## Bilan énergétique transmis

L'INA228 accumule matériellement l'énergie ; le programme le consulte environ
toutes les secondes hors opérations bloquantes. La radio ou HTTP peuvent retarder
une lecture sans arrêter cette accumulation. La puissance affichée est une mesure
moyennée par le composant ; ce dispositif ne constitue pas un oscilloscope de pics.

| Champ | Signification |
|---|---|
| `energy_status` | `waiting`, `ok`, `error` ou `disabled` |
| `energy_session` | Identifiant de démarrage et numéro de session du compteur |
| `energy_error` | Motif d'indisponibilité, lorsqu'il existe |
| `supply_voltage_v`, `supply_current_ma`, `power_w` | Dernières mesures disponibles |
| `energy_total_wh`, `energy_duration_s` | Énergie et durée mesurées depuis la référence de session |
| `power_session_mean_w` | Énergie de session divisée par sa durée |
| `energy_window_complete` | Validité de la couverture de la période d'agrégation |
| `energy_window_duration_s` | Durée réelle de la période énergétique |
| `energy_window_wh`, `power_window_mean_w` | Bilan de la période, uniquement si complète |

Ces champs s'ajoutent aux messages météo sans passer par leurs moyennes statistiques.
Les compteurs sont propres à une session, sans sauvegarde périodique en flash.
La première période est déclarée incomplète. Une erreur de lecture invalide la
période et la reprise ouvre une nouvelle session. Un compteur décroissant, une
configuration perdue ou un débordement sont signalés ; aucune extrapolation des
périodes manquantes n'est effectuée. Le récepteur doit enregistrer les messages,
respecter les identifiants de session et éviter de sommer les compteurs cumulés.

Pour le bilan quotidien, sommer les énergies de périodes complètes sans doublons
et conserver leur couverture temporelle ; une journée trouée n'est pas une journée
complète mesurée. Comparer les jours avec HC-12 seul, sessions Wi-Fi et activations
OLED. Les Wh/jour serviront au dimensionnement avec les pertes du futur convertisseur
et l'autonomie souhaitée. Le compteur USB ne mesure pas les pertes de l'adaptateur
secteur. Quantifier aussi la contribution du module de mesure et de sa LED.

## Vérifications

Sur ordinateur, sans carte connectée :

```text
python -m unittest discover -s tests -v
python -m compileall -q app sensors config.py wlan.py
```

Les tests simulent les périphériques et ne prouvent pas le fonctionnement matériel.
Avant la campagne terrain : démarrage à froid, ADC girouette, comptage vent/pluie,
HC-12 bidirectionnel, DS3231 sans réseau, Wi-Fi temporaire, cycles FET/OLED et
mesure INA228 sur charge connue. Voir le plan pour les critères détaillés.

Sources : [brochage C3 Seeed](https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/),
[fiche INA228 TI](https://www.ti.com/lit/ds/symlink/ina228.pdf),
[carte INA228 Adafruit](https://learn.adafruit.com/adafruit-ina228-i2c-power-monitor).
