# Titre : Simulation de lancers de dé
from lycee import *

# 600 lancers d'un dé à six faces
lancers = listeRandint(1, 6, 600)

# compte renvoie les valeurs obtenues et leurs effectifs
valeurs, effectifs = compte(lancers, "effectif")
print("Valeurs :", valeurs)
print("Effectifs :", effectifs)

# Diagramme en bâtons de la série
baton(lancers)
repere.show()

# ruff: noqa: F403, F405
