# Titre : PGCD et division euclidienne
from lycee import *

a = demande("Premier entier : ")
b = demande("Deuxième entier : ")

# Division euclidienne : a = b x quotient + reste
print("Quotient :", quotient(a, b))
print("Reste :", reste(a, b))
print("PGCD :", pgcd(a, b))

# ruff: noqa: F403, F405
