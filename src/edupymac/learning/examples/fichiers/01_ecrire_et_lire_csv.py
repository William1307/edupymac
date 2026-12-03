# Titre : Écrire et lire un fichier CSV
import csv

eleves = [("Alice", 14.5), ("Bruno", 9), ("Chloé", 16.25)]

# Écriture : le fichier est créé dans le dossier courant
with open("notes.csv", "w", newline="", encoding="utf-8") as f:
    ecrivain = csv.writer(f, delimiter=";")
    ecrivain.writerow(["nom", "note"])  # ligne d'en-tête
    ecrivain.writerows(eleves)

# Lecture : on relit le fichier et on calcule la moyenne
total = 0
with open("notes.csv", newline="", encoding="utf-8") as f:
    for ligne in csv.DictReader(f, delimiter=";"):
        print(ligne["nom"], "a eu", ligne["note"])
        total = total + float(ligne["note"])

print("Moyenne de la classe :", total / len(eleves))
