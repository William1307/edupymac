# Titre : Un nombre est-il premier ?
# Un nombre premier n'a que deux diviseurs : 1 et lui-même.


def est_premier(n):
    """Renvoie True si n est premier, False sinon."""
    if n < 2:
        return False
    d = 2
    # Il suffit de tester les diviseurs jusqu'à la racine carrée de n
    while d * d <= n:
        if n % d == 0:  # « % » donne le reste de la division
            return False
        d = d + 1
    return True


nombre = int(input("Entre un entier : "))
if est_premier(nombre):
    print(nombre, "est premier")
else:
    print(nombre, "n'est pas premier")
