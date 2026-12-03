# Titre : Spirale colorée
import turtle

t = turtle.Turtle()
t.speed(0)  # vitesse maximale
couleurs = ["red", "orange", "green", "blue"]

for i in range(120):
    t.color(couleurs[i % 4])  # on change de couleur à chaque segment
    t.forward(2 + i * 2)  # les segments s'allongent peu à peu
    t.left(91)

turtle.done()
