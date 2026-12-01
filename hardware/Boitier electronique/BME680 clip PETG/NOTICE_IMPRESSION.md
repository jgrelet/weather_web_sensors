# Boitier BME680 clipsable sur le support Stevenson

Modele realise dans Fusion via son serveur MCP, le 1er decembre 2026.

## Fichiers a utiliser

- `Clip_essai_14x5_Fusion.3mf` : clip seul, a imprimer en premier.
- `BME680_clip_plateau_Fusion.3mf` : boitier modifie et couvercle d'origine, disposes pour l'impression.
- `BME680_clip_Fusion.f3d` : modele Fusion avec historique et parametres du clip.
- Les trois STL sont egalement fournis, dans la meme orientation que les 3MF.

Les 3MF contiennent la geometrie, sans profil de trancheur ni G-code.

## Montage et dimensions

- Barre mesuree : largeur 14 mm, epaisseur 5 mm.
- Logement du clip : largeur 14,4 mm, epaisseur 5,3 mm.
- Bras : epaisseur 1,2 mm, conges de racine R0,8 mm, rampes d'entree.
- Clip continu sur 14 mm de hauteur.
- Deux pions de diametre 2,4 mm et de saillie 0,6 mm, espaces de 10 mm.

Presenter les pions dans la partie arrondie de deux gouttes successives, puis appuyer progressivement sur le boitier pour engager les deux crochets autour des bords de la barre. Les pions limitent le glissement vertical. Le passage des fils et le couvercle d'origine sont conserves.

## Impression en PETG blanc

1. Utiliser votre profil PETG habituel. Point de depart : buse 0,4 mm, couches de 0,2 mm, quatre parois ; les bras fins seront constitues essentiellement de parois.
2. Garder l'orientation fournie, sur chant : la flexion des bras se fait dans le plan des couches.
3. Le clip d'essai peut etre imprime sans supports. Un brim de 3 a 5 mm peut aider l'adherence.
4. Pour le boitier complet, verifier l'apercu du tranchage : les tenons interieurs de la carte et les parties hautes de la cavite peuvent demander des supports localises. Eviter de remplir les espaces souples du clip de supports difficiles a retirer.
5. Le couvercle est deja pose a plat.

Tester le clip seul sur la barre avant d'imprimer le boitier. L'emboitement et la tenue dependent du PETG et de l'imprimante et ne sont pas encore verifies physiquement. Si l'effort est excessif, ne pas forcer : augmenter les jeux dans Fusion, puis reimprimer le clip d'essai.

## Modification dans Fusion

Les principaux parametres sont `barre_largeur`, `barre_epaisseur`, `jeu_largeur`, `jeu_epaisseur`, `bras_epaisseur`, `crochet_saillie`, `rayon_racine` et `pas_gouttes`.

Le corps et le couvercle d'origine proviennent des maillages fournis, convertis en solides facettes. Le profil, les cotes, l'extrusion, les conges et les pions du clip sont des fonctions natives Fusion. Les deux esquisses du clip sont entierement contraintes.

L'archive Fusion contient aussi un clip d'essai et le support Stevenson de reference, masques. Ne pas exporter tous les composants pour l'impression : utiliser les fichiers 3MF/STL fournis, qui excluent le support de reference.

## Verifications realisees

- Aucune interference geometrique entre le boitier clipse et le support d'origine.
- Aucune interference entre le boitier et le couvercle dans sa position de fermeture.
- Aucune erreur ni avertissement dans les fonctions Fusion.
- Variation des dimensions de barre a 14,2 x 5,2 mm, recalcul valide, puis retour a 14 x 5 mm.
- STL fermes et orientes, avec une seule composante connexe par piece ; dessous positionne a Z=0.
- Dimensions hors tout du boitier modifie : 20,7 x 22,6 x 19,5 mm ; dimensions dans l'orientation d'impression : 20,7 x 19,5 x 22,6 mm.

Ces controles portent sur la geometrie. La tenue du clip et la resistance aux clipsages repetes restent a confirmer par impression. Le controle d'interference a utilise le support interieur fourni, pas l'ensemble des lamelles de l'abri.
