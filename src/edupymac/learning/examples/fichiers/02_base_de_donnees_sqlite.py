# Titre : Petite base de données SQLite
import sqlite3

# Le fichier « livres.db » est créé s'il n'existe pas
base = sqlite3.connect("livres.db")
curseur = base.cursor()

curseur.execute("DROP TABLE IF EXISTS livre")
curseur.execute("CREATE TABLE livre (titre TEXT, annee INTEGER)")
curseur.executemany(
    "INSERT INTO livre VALUES (?, ?)",
    [("Candide", 1759), ("Germinal", 1885), ("Le Petit Prince", 1943)],
)
base.commit()

# Une requête : les livres publiés après 1800, du plus ancien au plus récent
curseur.execute("SELECT titre, annee FROM livre WHERE annee > 1800 ORDER BY annee")
for titre, annee in curseur.fetchall():
    print(titre, "(", annee, ")")

base.close()
