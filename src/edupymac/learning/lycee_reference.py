"""Reference of the public functions of the `lycee` package (descriptions written for edupymac)."""

from __future__ import annotations

from dataclasses import dataclass

# Version of the `lycee` wheel these entries were written against (PyPI).
LYCEE_VERSION = "2.6.1"


@dataclass(frozen=True)
class LyceeFunction:
    """One documented function of the lycee module."""

    name: str
    signature: str
    description: str
    example: str


# (signature, description, example): the name is the part of the signature before "(".
_ENTRIES: list[tuple[str, str, str]] = [
    # --- Entrées et sorties
    (
        "texte_demande(message)",
        "Affiche le message puis renvoie ce que l'utilisateur tape, sous forme de texte.",
        'nom = texte_demande("Ton prénom ? ")',
    ),
    (
        "demande(message)",
        "Affiche le message puis renvoie la valeur tapée, interprétée comme un nombre.",
        'age = demande("Ton âge ? ")',
    ),
    (
        "liste_demande(message)",
        "Demande une suite de valeurs séparées par des virgules et les renvoie dans une liste.",
        'valeurs = liste_demande("Valeurs : ")',
    ),
    (
        "fich2chaine(fichier)",
        "Lit un fichier texte et renvoie son contenu dans une chaîne. "
        "Sans nom de fichier, une fenêtre propose d'en choisir un.",
        'texte = fich2chaine("exemple.txt")',
    ),
    (
        "chaine2fich(chaine, fichier)",
        "Enregistre la chaîne dans un fichier texte et renvoie True. "
        "Sans nom de fichier, une fenêtre demande où enregistrer.",
        'chaine2fich("Bonjour", "salut.txt")',
    ),
    (
        "CSV2liste(num, fichier, sep, dec)",
        "Extrait d'un fichier CSV une ligne (num est un entier) ou une colonne "
        "(num est une lettre, 'A' à 'Z'). Les séparateurs par défaut sont ';' et '.'.",
        'colonne = CSV2liste("A", "donnees.csv")',
    ),
    (
        "liste2CSV(liste, fichier)",
        "Écrit les éléments d'une liste dans un fichier, un élément par ligne.",
        'liste2CSV([1, 2, 3], "sortie.csv")',
    ),
    # --- Calcul
    (
        "pgcd(a, b)",
        "Plus grand diviseur commun de deux entiers.",
        "print(pgcd(84, 36))",
    ),
    (
        "abs2(x)",
        "Valeur absolue de x, c'est-à-dire sa distance à zéro.",
        "print(abs2(-4.5))",
    ),
    (
        "puissance(a, n)",
        "Renvoie a élevé à la puissance n.",
        "print(puissance(2, 10))",
    ),
    (
        "reste(a, b)",
        "Reste de la division euclidienne de a par b (toujours positif ou nul, b non nul).",
        "print(reste(-7, 3))",
    ),
    (
        "quotient(a, b)",
        "Quotient de la division euclidienne de a par b (b non nul).",
        "print(quotient(17, 5))",
    ),
    (
        "sqrt(x)",
        "Racine carrée d'un nombre positif.",
        "print(sqrt(49))",
    ),
    (
        "factorial(n)",
        "Factorielle de l'entier n : le produit 1 × 2 × … × n.",
        "print(factorial(5))",
    ),
    (
        "floor(x)",
        "Partie entière de x : le plus grand entier inférieur ou égal à x.",
        "print(floor(-2.3))",
    ),
    (
        "exp(x)",
        "Image de x par la fonction exponentielle.",
        "print(exp(1))",
    ),
    (
        "ln(x)",
        "Logarithme népérien d'un nombre strictement positif.",
        "print(ln(10))",
    ),
    (
        "binomial(n, p)",
        "Coefficient binomial « p parmi n » : nombre de façons de choisir p éléments parmi n.",
        "print(binomial(5, 2))",
    ),
    # --- Trigonométrie
    ("cos(angle)", "Cosinus d'un angle donné en radians.", "print(cos(pi))"),
    ("sin(angle)", "Sinus d'un angle donné en radians.", "print(sin(pi / 2))"),
    ("tan(angle)", "Tangente d'un angle donné en radians.", "print(tan(pi / 4))"),
    ("acos(x)", "Angle en radians dont le cosinus est x.", "print(acos(0.5))"),
    ("asin(x)", "Angle en radians dont le sinus est x.", "print(asin(0.5))"),
    ("atan(x)", "Angle en radians dont la tangente est x.", "print(atan(1))"),
    ("cosD(angle)", "Cosinus d'un angle donné en degrés.", "print(cosD(60))"),
    ("sinD(angle)", "Sinus d'un angle donné en degrés.", "print(sinD(30))"),
    ("tanD(angle)", "Tangente d'un angle donné en degrés.", "print(tanD(45))"),
    ("acosD(x)", "Angle en degrés dont le cosinus est x.", "print(acosD(0.5))"),
    ("asinD(x)", "Angle en degrés dont le sinus est x.", "print(asinD(0.5))"),
    ("atanD(x)", "Angle en degrés dont la tangente est x.", "print(atanD(1))"),
    # --- Hasard
    (
        "randint(min, max)",
        "Entier tiré au hasard entre min et max, bornes comprises.",
        "print(randint(1, 6))",
    ),
    (
        "choice(liste)",
        "Un élément de la liste, tiré au hasard.",
        'print(choice(["pile", "face"]))',
    ),
    (
        "random()",
        "Nombre décimal tiré au hasard dans l'intervalle [0 ; 1[.",
        "print(random())",
    ),
    (
        "uniform(min, max)",
        "Nombre décimal tiré au hasard dans l'intervalle [min ; max[.",
        "print(uniform(2, 5))",
    ),
    (
        "listeRand(n)",
        "Liste de n nombres décimaux tirés au hasard dans [0 ; 1[.",
        "print(listeRand(5))",
    ),
    (
        "listeRandint(min, max, n)",
        "Liste de n entiers tirés au hasard entre min et max (bornes comprises).",
        "print(listeRandint(1, 6, 10))",
    ),
    (
        "tirageBinomial(n, p)",
        "Simule une loi binomiale B(n, p) : nombre de succès en n épreuves de probabilité p.",
        "print(tirageBinomial(10, 0.3))",
    ),
    (
        "expovariate(l)",
        "Tirage au hasard selon une loi exponentielle de paramètre l (l > 0).",
        "print(expovariate(0.5))",
    ),
    (
        "gauss(mu, sigma)",
        "Tirage au hasard selon une loi normale d'espérance mu et d'écart-type sigma.",
        "print(gauss(100, 15))",
    ),
    (
        "normalFRep(a, b, mu, sigma)",
        "Probabilité P(a < X < b) quand X suit la loi normale d'espérance mu "
        "et d'écart-type sigma.",
        "print(normalFRep(-1, 1, 0, 1))",
    ),
    (
        "invNorm(k, mu, sigma)",
        "Réel x tel que P(X < x) = k pour la loi normale d'espérance mu et d'écart-type sigma.",
        "print(invNorm(0.975, 0, 1))",
    ),
    # --- Listes et chaînes
    (
        "intervalle(debut, fin, n)",
        "Liste de n nombres régulièrement espacés entre debut et fin (n vaut 500 par défaut).",
        "xs = intervalle(0, 1, 11)",
    ),
    (
        "range(debut, fin, pas)",
        "Comme le range de Python, mais renvoie directement une liste d'entiers.",
        "print(range(2, 10, 2))",
    ),
    (
        "len(objet)",
        "Longueur d'une chaîne de caractères ou d'une liste.",
        'print(len("bonjour"))',
    ),
    (
        "codeAAP(caractere)",
        "Rang d'un caractère dans l'alphabet « Amiens Python » (0 s'il est inconnu).",
        'print(codeAAP("A"))',
    ),
    (
        "decodeAAP(rang)",
        "Caractère situé à ce rang dans l'alphabet « Amiens Python ».",
        "print(decodeAAP(5))",
    ),
    (
        "affiche_poly(coefficients)",
        "Écrit un polynôme sous forme de texte : l'élément d'indice n est le coefficient de X^n.",
        "print(affiche_poly([1, 0, -3, 2]))",
    ),
    (
        "centres(bornes)",
        "Renvoie la liste des milieux de deux bornes consécutives (une valeur de moins).",
        "print(centres([0, 10, 20, 40]))",
    ),
    # --- Vecteurs
    (
        "vecteur(x, y, z)",
        "Crée un vecteur du plan (x, y) ou de l'espace (x, y, z) ; z est facultatif.",
        "v = vecteur(3, 4)",
    ),
    (
        "norme(v)",
        "Norme (longueur) d'un vecteur du plan ou de l'espace.",
        "print(norme(vecteur(3, 4)))",
    ),
    (
        "abscisse(v)",
        "Première coordonnée d'un vecteur.",
        "print(abscisse(vecteur(3, 4)))",
    ),
    (
        "ordonnee(v)",
        "Deuxième coordonnée d'un vecteur.",
        "print(ordonnee(vecteur(3, 4)))",
    ),
    (
        "cote(v)",
        "Troisième coordonnée d'un vecteur de l'espace.",
        "print(cote(vecteur(1, 2, 3)))",
    ),
    # --- Statistiques
    (
        "compte(liste, option)",
        "Trie la liste et supprime les doublons. Avec l'option 'effectif' ou 'frequence', "
        "renvoie aussi les effectifs ou les fréquences.",
        "valeurs, effectifs = compte([2, 5, 2, 3], 'effectif')",
    ),
    (
        "moyenne(xi, ni)",
        "Moyenne d'une série. ni (les effectifs) est facultatif ; "
        "si xi contient les bornes de classes, ce sont leurs centres qui servent.",
        "print(moyenne([12, 15, 9, 12]))",
    ),
    (
        "mediane(xi, ni, option)",
        "Médiane d'une série. ni (les effectifs) est facultatif. "
        "L'option 1 (par défaut) donne la valeur centrale, l'option 2 la première valeur "
        "qui dépasse 50 % de l'effectif.",
        "print(mediane([8, 12, 15, 9, 12]))",
    ),
    (
        "quartile(xi, ni, valeur)",
        "Quartiles d'une série. valeur = 1 ou 3 donne un seul quartile, "
        "sinon le premier et le troisième sont renvoyés ensemble.",
        "q1, q3 = quartile([8, 12, 15, 9, 12, 17, 14, 10])",
    ),
    (
        "decile(xi, ni, valeur)",
        "Déciles d'une série. valeur = 1 ou 9 donne un seul décile, "
        "sinon le premier et le neuvième sont renvoyés ensemble.",
        "d1, d9 = decile(list(range(1, 101)))",
    ),
    (
        "variance(xi, ni)",
        "Variance d'une série. ni (les effectifs) est facultatif.",
        "print(variance([2, 4, 4, 6]))",
    ),
    (
        "ecartype(xi, ni)",
        "Écart-type d'une série (racine carrée de la variance).",
        "print(ecartype([2, 4, 4, 6]))",
    ),
    (
        "ECC(xi, ni)",
        "Effectifs cumulés croissants : renvoie les valeurs et les effectifs cumulés.",
        "valeurs, cumules = ECC([1, 2, 2, 3, 3, 3])",
    ),
    (
        "FCC(xi, ni)",
        "Fréquences cumulées croissantes : renvoie les valeurs et les fréquences cumulées.",
        "valeurs, cumulees = FCC([1, 2, 2, 3, 3, 3])",
    ),
    (
        "ajustement_affine(X, Y)",
        "Droite de régression de Y en X par les moindres carrés : renvoie (m, p) pour y = m x + p.",
        "m, p = ajustement_affine([1, 2, 3, 4], [2, 4.1, 5.9, 8])",
    ),
    # --- Graphiques
    (
        "baton(xi, ni, couleur)",
        "Trace le diagramme en bâtons d'une série. ni (effectifs) et couleur sont facultatifs.",
        "baton([1, 2, 2, 3, 3, 3])\nrepere.show()",
    ),
    (
        "histop(liste, classes)",
        "Trace l'histogramme d'aire totale 1. classes est un nombre de classes "
        "(10 par défaut) ou la liste des bornes.",
        "histop(listeRand(200), 8)\nrepere.show()",
    ),
    (
        "barre(liste, a, pas)",
        "Trace un diagramme en barres. Seule la liste : 10 classes ; avec a : a classes ; "
        "avec a et pas : a est le centre de la première classe et pas sa largeur.",
        "barre(listeRandint(1, 6, 100), 6)\nrepere.show()",
    ),
    (
        "polygoneECC(xi, ni, couleur)",
        "Trace le polygone des effectifs cumulés croissants (pour des classes : "
        "xi contient une borne de plus que ni).",
        "polygoneECC([0, 10, 20, 30], [4, 7, 3])\nrepere.show()",
    ),
    (
        "polygoneFCC(xi, ni, couleur)",
        "Trace le polygone des fréquences cumulées croissantes (pour des classes : "
        "xi contient une borne de plus que ni).",
        "polygoneFCC([0, 10, 20, 30], [4, 7, 3])\nrepere.show()",
    ),
]

LYCEE_FUNCTIONS: list[LyceeFunction] = [
    LyceeFunction(sig.split("(", 1)[0], sig, desc, example) for sig, desc, example in _ENTRIES
]
