# Titre : Histogramme de valeurs aléatoires
import random

import matplotlib.pyplot as plt

# On somme deux dés : la valeur la plus fréquente est 7
sommes = [random.randint(1, 6) + random.randint(1, 6) for _ in range(1000)]

plt.hist(sommes, bins=range(2, 14), align="left", rwidth=0.9)
plt.xlabel("Somme des deux dés")
plt.ylabel("Effectif")
plt.title("1000 lancers de deux dés")
plt.show()
