# Titre : Table de multiplication
# Ce programme affiche la table de multiplication d'un nombre choisi.

n = int(input("Quelle table veux-tu afficher ? "))

# Une boucle « for » répète les instructions pour k = 1, 2, ..., 10
for k in range(1, 11):
    print(n, "x", k, "=", n * k)
