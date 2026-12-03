# Titre : Tracer un carré avec la tortue
import turtle

t = turtle.Turtle()

# Un carré : 4 fois « avancer puis tourner de 90 degrés »
for _ in range(4):
    t.forward(100)
    t.left(90)

turtle.done()
