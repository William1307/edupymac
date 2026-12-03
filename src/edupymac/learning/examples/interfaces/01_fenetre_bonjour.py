# Titre : Fenêtre de bienvenue
import tkinter as tk

fenetre = tk.Tk()
fenetre.title("Bonjour")

# Un texte, un champ de saisie et un bouton
tk.Label(fenetre, text="Comment t'appelles-tu ?").pack(padx=20, pady=5)
nom = tk.Entry(fenetre)
nom.pack(padx=20)
message = tk.Label(fenetre, text="")
message.pack(pady=5)


def saluer():
    """Appelée quand on clique sur le bouton."""
    message.config(text="Bonjour " + nom.get() + " !")


tk.Button(fenetre, text="Saluer", command=saluer).pack(pady=10)
fenetre.mainloop()
