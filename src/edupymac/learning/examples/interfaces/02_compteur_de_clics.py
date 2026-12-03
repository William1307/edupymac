# Titre : Compteur de clics
import tkinter as tk

fenetre = tk.Tk()
fenetre.title("Compteur")

compte = 0  # le nombre de clics
affichage = tk.Label(fenetre, text="0", font=("Helvetica", 32))
affichage.pack(padx=40, pady=10)


def ajouter():
    global compte  # on modifie la variable définie hors de la fonction
    compte = compte + 1
    affichage.config(text=str(compte))


def remettre_a_zero():
    global compte
    compte = 0
    affichage.config(text="0")


tk.Button(fenetre, text="+1", command=ajouter).pack(side="left", padx=10, pady=10)
tk.Button(fenetre, text="Zéro", command=remettre_a_zero).pack(side="right", padx=10, pady=10)
fenetre.mainloop()
