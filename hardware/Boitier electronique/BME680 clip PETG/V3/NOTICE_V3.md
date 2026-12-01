# BME680 V3 : picots Ø2 mm et capot verrouillable

## Fichiers

- `BME680_V3_plateau.3mf` : boîtier V3 et capot V3 orientés pour impression.
- `BME680_V3_Fusion.f3d` : modèle Fusion natif avec historique de construction.
- `Boitier_BME680_V3.stl` et `Capot_verrouillable_V3.stl` : pièces séparées.
- `Capot_verrouillable_V3.3mf` : capot seul.

Les 3MF contiennent la géométrie, sans profil de trancheur ni G-code.

## Modifications

- Deux picots internes de carte à **Ø2 mm**, aux mêmes positions et avec le même sommet qu'en V2. Ils sont reconstruits en cylindres natifs et ancrés dans le fond.
- Deux véritables glissières dans le boîtier, avec appui inférieur et lèvre supérieure retenant les bords du capot.
- Capot plein renforcé à **1,2 mm au centre**. Les bords coulissants et la languette souple restent à **0,8 mm**.
- Passage vertical des glissières : **1,2 mm**, soit 0,2 mm de jeu de chaque côté des bords de 0,8 mm.
- Languette latérale de 8,5 mm de longueur, 1 mm de largeur et 0,8 mm d'épaisseur, dégagée par une fente de 0,5 mm.
- Cran avec rampe d'insertion et logement dans la paroi. L'engagement latéral nominal est de 0,4 mm.

Le clip de fixation à la barre est conservé dans sa géométrie V2 validée à l'impression. Le capot reste plein et la sortie des fils de 10 × 4 mm utiles sous le capot est conservée.

## Fermer et ouvrir

1. Orienter la petite prise du capot vers le dégagement du capteur.
2. Introduire les deux bords du capot dans les glissières, du côté du capteur.
3. Faire coulisser vers l'extrémité opposée jusqu'à engagement du cran latéral.
4. Pour ouvrir, appuyer vers l'intérieur sur l'ergot visible dans la petite fenêtre latérale, avec l'ongle, puis tirer le capot par sa prise.

Le capot ne se retire pas en le soulevant : les lèvres des glissières retiennent ses bords.

## Impression

**Réimprimer le boîtier et le capot pour utiliser cette nouvelle fermeture.** Le boîtier V2 ne possède pas ces glissières ni le logement du verrou.

Utiliser le PETG blanc et le profil déjà validé. Conserver les orientations fournies : boîtier sur chant, capot à plat, renforts vers le haut. Un point de départ reste une buse de 0,4 mm, des couches de 0,2 mm et quatre parois.

Vérifier l'aperçu du trancheur pour les supports locaux à l'intérieur du boîtier, notamment les picots et l'entrée des glissières. Les supports doivent pouvoir être retirés sans rester dans les rainures. Le capot s'imprime sans supports ; garder libres les fentes de sa languette.

Contrôler la présence de bavures dans les rainures et les fentes avant l'essai. Le coulissement et la tenue du cran restent à confirmer après impression.

## Vérifications réalisées

- Deux surfaces cylindriques de picots mesurées à Ø2 mm dans Fusion.
- Boîtier et capot : chacun un solide et une seule composante connexe dans le STL.
- Maillages fermés et orientés ; dessous à Z=0 dans les fichiers d'impression.
- Aucune erreur ni avertissement dans les fonctions Fusion finales.
- Aucune interférence géométrique entre le boîtier et le capot fermé, ni avec le support Stevenson de référence.
- Coulissement contrôlé à dix positions de -18 à 0 mm, avec le cran retiré du calcul pour représenter son effacement lors du déverrouillage. Aucun recouvrement mesuré.
- Contrôle géométrique du cran rétabli en position fermée : aucun recouvrement mesuré.

La flexion réelle de la languette n'a pas été simulée ni testée sur une impression V3. Les références et le clip d'essai conservés dans le F3D sont masqués ; employer les fichiers 3MF/STL fournis pour l'impression.
