# BME680 - revision V2 pour PETG blanc et fils soudes

## Fichiers d'impression verifies

- `Clip_essai_V2_14x5.3mf` : clip seul a imprimer avant le boitier.
- `BME680_V2_plateau.3mf` : boitier et capot plein, disposes pour impression.
- `Boitier_BME680_clip_V2.stl`, `Clip_essai_V2_14x5.stl`, `Capot_plein_V2.stl` : memes geometries en STL.
- `BME680_clip_V2_Fusion.f3d` : archive Fusion native definitive, avec historique et parametres.

Les 3MF contiennent les geometries sans profil de trancheur. Garder l'orientation fournie. Employer le profil PETG habituel, par exemple couches de 0,2 mm et quatre parois avec buse de 0,4 mm. Le clip seul est oriente pour une impression sans supports. Verifier les besoins de supports localises a l'interieur du boitier complet.

## Modifications par rapport a la V1

- Logement de barre : 14,2 x 5,1 mm au lieu de 14,4 x 5,3 mm, soit reduction de 0,2 mm dans les deux directions.
- Saillie interieure de chaque crochet : 1,7 mm au lieu de 0,7 mm, soit +1 mm.
- Hauteur du clip : 16 mm au lieu de 14 mm.
- Saillie des deux tetons : 3,6 mm au lieu de 0,6 mm, soit +3 mm.
- Tetons centres sur la hauteur du clip, entraxe conserve a 10 mm. Matiere entre chaque teton et le bord correspondant : 1,8 mm.
- Fenetre de barrette coudee du capot coulissant rebouchee a l'epaisseur d'origine, 0,8 mm.
- Sortie pour fils soudes sur la paroi opposee au degagement du capteur : largeur 10 mm et hauteur utile 4 mm sous le capot ferme.

La sortie des fils est ouverte vers le haut pour poser les fils avant de fermer le capot. La decoupe du boitier nu mesure donc 5,8 mm de haut ; le passage utile sous le capot ferme mesure 4 mm.

## Fixation du clip au boitier

Le clip est fusionne au dos du boitier dans le modele. Le boitier complet et son clip s'impriment en une seule piece, sans vis ni colle. Le clip d'essai est seulement une eprouvette pour verifier l'emboitement sur la barre, pas une piece a coller ensuite au boitier.

## Controles

Les fonctions du modele ont ete recalculees sans erreur. Aucune interference avec la barre ni avec le capot ferme n'a ete mesuree. Les STL fournis sont fermes, orientes et comportent chacun une seule composante connexe ; leur dessous est a Z=0. Le plateau 3MF contient uniquement le boitier principal et le capot plein.

La tenue reelle du nouveau clip reste a confirmer par l'impression d'essai.

L'archive Fusion native definitive a ete enregistree et controlee apres reprise de Fusion. Le boitier comporte un seul solide ; un petit vestige detache de l'ancienne paroi a ete retire par une fonction native de l'historique. Ce vestige etait deja exclu des fichiers d'impression ci-dessus. L'archive definitive contient les composants de reference et d'essai masques : employer les 3MF/STL fournis pour l'impression.
