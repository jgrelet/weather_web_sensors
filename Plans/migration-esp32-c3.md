# Migration ESP32C3 et campagne énergétique

Branche : `esp32-c3`, créée depuis `main`. Début : 1 décembre 2026.

## Objectif et décisions retenues

Préparer la station pour un prototype terrain alimenté en USB, mesurer sa
consommation sur plusieurs semaines, puis dimensionner panneau solaire et batterie.
Le matériel d'essai antérieur est un XIAO ESP32S3 ; il ne valide pas le C3.

- BME680 seul pour température, humidité, pression et gaz ; vent et pluie conservés.
- DS3231, HC-12 sur UART0, Wi-Fi, profils et commandes distantes conservés.
- SSD1306 128×64 ; AM312 lu par le C3, alimentation OLED commandée par MOSFET P.
- INA228 I2C, shunt R015 nominal 0,015 Ω, énergie matérielle et sessions explicites.
- Fonctionnement continu ; aucune veille du C3, aucun dimensionnement solaire à ce stade.
- Le README racine contient le câblage de référence de cette branche. Les anciens
  fichiers matériels restent inchangés et ne représentent pas le nouveau montage.

## 1. Préparation et configuration

- [x] Créer la branche dédiée sans déplacer les fichiers non suivis existants.
- [x] Conserver une archive clairement identifiée des anciennes instructions Pico.
- [x] Configurer I2C0 GPIO6/7 à 100 kHz et UART0 TX21/RX20 à 9600 bauds.
- [x] Affecter girouette GPIO3, vent GPIO4, pluie GPIO5, AM312 GPIO10, FET GPIO2.
- [x] Supprimer la dépendance à la LED Pico et les anciens pilotes/tests retirés.
- [ ] Relever référence/révision exacte du XIAO C3 et version MicroPython installée.
- [ ] Vérifier REPL USB et UART0 indépendants, puis démarrages à froid avec le HC-12.

Critère : démarrage autonome depuis USB sans intervention de l'éditeur et console
de maintenance utilisable sans envoyer ses échanges dans la radio.

## 2. Acquisition et heure

- [x] Partager le bus I2C entre BME680, écran et moniteur d'énergie.
- [x] Exiger l'identifiant BME680 0x61 ; retirer le remplacement automatique BMP280.
- [x] Conserver corrections de calibration, profils, agrégations et transports.
- [x] Convertir l'origine ESP32 (2000) en timestamps Unix pour les messages sortants
  et effectuer la conversion inverse pour la commande `set_time`.
- [x] Protéger la lecture/remise à zéro des compteurs d'impulsions contre les IRQ.
- [x] Rendre l'atténuation ADC et la table de direction configurables ; publier la
  valeur brute sans direction tant que la calibration n'est pas renseignée.
- [ ] Scanner le bus : BME680 0x77/0x76, DS3231 0x68 ; vérifier les rappels au 3,3 V.
- [ ] Comparer les mesures BME680 à une référence stable ; relever les écarts.
- [ ] Calibrer chaque position de girouette, renseigner la table et tester avec Wi-Fi.
- [ ] Vérifier impulsions connues, vitesse et cumul pluie sur plusieurs acquisitions.
- [ ] Mettre à l'heure le DS3231, couper l'alimentation principale, redémarrer sans
  réseau et vérifier date, UTC, rendu Europe/Paris et timestamps côté récepteur.

Critère : mesures cohérentes, aucune direction inventée, aucune régression du
comptage ou du protocole de temps. La calibration physique reste indispensable.

## 3. Affichage et présence

- [x] Lire l'AM312 en numérique et conserver le délai de visibilité de 20 secondes.
- [x] Commander le FET actif bas et réinitialiser le contrôleur après coupure.
- [x] Tolérer écran absent/déconnecté ; limiter les tentatives de réinitialisation.
- [x] Conserver l'inhibition de présence liée aux transmissions radio existante.
- [ ] Choisir le MOSFET P compatible VGS -2,5 V et confirmer son brochage réel.
- [ ] Monter résistance série de grille 330 Ω et rappel grille/source 47 kΩ.
- [ ] Vérifier extinction pendant reset et démarrages fiables sur GPIO2.
- [ ] Mesurer VCC OLED éteint ; vérifier la réalimentation par SDA/SCL et ajouter
  une isolation I2C si nécessaire avant de déclarer l'extinction électrique validée.
- [ ] Vérifier qu'écran éteint, RTC/BME680/INA228 restent accessibles.
- [ ] Répéter présence, expiration, rallumage et émissions radio, sans blocage I2C.

Critère : dernier relevé réaffiché, pas de faux maintien sous tension, bus partagé
fonctionnel dans tous les états. L'essai logiciel ne valide pas l'étage électrique.

## 4. Mesure INA228 et export

- [x] Implémenter les registres MicroPython sans dépendances CircuitPython.
- [x] Vérifier identités constructeur/composant et calibrer pour R015, plage 2 A.
- [x] Configurer les conversions continues ; lire le compteur environ chaque seconde.
- [x] Calculer les différences sur les entiers bruts avant conversion en Wh.
- [x] Séparer énergie/période/session des statistiques numériques météo.
- [x] Signaler absence, erreur I2C, configuration perdue, compteur décroissant et
  débordements ; invalider les périodes concernées et ouvrir une session à la reprise.
- [x] Ajouter les champs aux messages et une section énergétique sur la page web.
- [x] Ajouter un diagnostic autonome `test/testing_ina228.py`.
- [ ] Réceptionner le module ; confirmer shunt R015, adresse 0x40 et pont VBUS.
- [ ] Installer le shunt avant toute branche d'alimentation, sans seconde arrivée USB.
- [ ] Contrôler tension, courant et puissance sur charge connue et instrument indépendant.
- [ ] Comparer Wh mesurés à puissance stable × durée ; relever l'erreur relative.
- [ ] Déconnecter/reconnecter l'INA228 et vérifier météo continue, erreur explicite et
  changement de session ; effectuer aussi un redémarrage complet.
- [ ] Contrôler la conservation des champs supplémentaires par le récepteur existant.

Critère : aucune moyenne publiée comme complète après interruption ; erreurs
mesurées documentées. La précision nominale du composant ne vaut pas calibration
du module, du shunt et du câblage reçus.

## 5. Vérifications logicielles et intégration

- [x] Ajouter des tests hôtes pour conversions INA228, signe du courant, énergie,
  sessions, défauts, retour à zéro, débordements et franchissement de ticks.
- [x] Tester cycles FET/OLED, absence d'écran et restauration du dernier relevé.
- [x] Tester horodatage Unix sur les deux origines, protocole radio, page web et
  séparation des statistiques énergétiques.
- [x] Exécuter la suite finale et inscrire le résultat ci-dessous.
- [x] Vérifier la compilation syntaxique et `git diff --check`.
- [ ] Tester sur C3 le mode HC-12 et les commandes statut/profil/heure/Wi-Fi.
- [ ] Tester activation Wi-Fi temporaire, accès HTTP, NTP et expiration de session.
- [ ] Contrôler une période complète `prod`, mémoire libre et taille/durée des messages.

Commandes hôtes : `python -m unittest discover -s tests -v` puis
`python -m compileall -q app sensors test tests tools utils config.py wlan.py`.
Les tests hôtes simulent les périphériques ; aucun flashage ni essai C3 n'est implicite.

## 6. Campagne de consommation

À démarrer après les validations électriques et fonctionnelles précédentes.

- [ ] Figer configuration, version MicroPython et révision du code testée.
- [ ] Archiver les messages sur le récepteur avec date de réception et session.
- [ ] Mesurer plusieurs semaines en profil terrain avec usage OLED/Wi-Fi représentatif.
- [ ] Comparer des séquences identifiées : HC-12 seul, Wi-Fi actif, OLED actif.
- [ ] Relever les interruptions/redémarrages et la couverture effective des journées.
- [ ] Établir Wh/jour, puissance moyenne et variation selon les usages ; ne sommer
  ni les compteurs cumulés ni les messages retransmis en double.
- [ ] Quantifier la consommation du module de mesure et de sa LED.
- [ ] Dimensionner ensuite batterie/panneau avec autonomie souhaitée, pertes de
  conversion et conditions solaires du lieu d'installation.

## Résultats et points ouverts

Validation logicielle du 1 décembre 2026 : **22 tests hôtes réussis** sous CPython
3.14.8 ; compilation syntaxique des modules et diagnostics réussie ;
`git diff --check` sans erreur. Aucune mesure de durée réelle ni consommation
n'est déduite des simulations.
Aucun essai physique sur XIAO ESP32C3, FET ou INA228 effectué dans cette intervention.
Firmware exact, référence MOSFET, isolation éventuelle de l'écran, calibration
girouette et validation côté récepteur restent ouverts.

Les modifications sont locales à la branche ; aucune publication ni modification
du projet d'essai ESP32S3 n'est incluse.
