# Titre : Suite de Fibonacci
# Chaque terme est la somme des deux précédents : 1, 1, 2, 3, 5, 8, ...

n = int(input("Combien de termes veux-tu ? "))

a, b = 1, 1  # les deux premiers termes
termes = []  # une liste pour garder les termes calculés
for _ in range(n):
    termes.append(a)
    a, b = b, a + b  # on décale : le nouveau « a » est l'ancien « b »

print(termes)
