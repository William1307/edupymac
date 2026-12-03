# Titre : Courbe d'une fonction
import matplotlib.pyplot as plt
import numpy as np

# 200 valeurs de x régulièrement réparties entre -3 et 3
x = np.linspace(-3, 3, 200)
y = x**3 - 3 * x  # la fonction f(x) = x³ - 3x

plt.plot(x, y, label="f(x) = x³ - 3x")
plt.axhline(0, color="gray")  # l'axe des abscisses
plt.title("Courbe d'une fonction")
plt.legend()
plt.grid(True)
plt.show()
