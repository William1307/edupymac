# Titre : Statistiques d'une série
# Le module lycee fournit des fonctions toutes prêtes pour les statistiques.
from lycee import *

notes = [8, 12, 15, 9, 12, 17, 14, 12, 10, 6]

print("Moyenne :", moyenne(notes))
print("Médiane :", mediane(notes))
print("Quartiles :", quartile(notes))
print("Écart-type :", ecartype(notes))

# ruff: noqa: F403, F405
