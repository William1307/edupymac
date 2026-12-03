# Installation et Configuration

> Source : http://edupython.free.fr/documentation-sauvegarde/index0ea0.html?title=Installation_et_Configuration

## Installation et Configuration

Un des grands avantages d'EduPython est sa facilité d'installation. Lancer son exécutable d'installation et tout est installé (Python+Librairies+Editeur débuggeur).
Néanmoins, voici quelques informations pouvant être utiles :

### Installation

La version 3.0 est sortie le 7/9/2020 [http://edupython.tuxfamily.org/](../index.html). Elle mets à jour de nombreux modules ce qui devenait absolument nécessaire pour les versions 2.6 et antérieures. Elle intègre aussi toutes les librairies utiles aux enseignements SNT et NSI ainsi que la possibilité de faire de la 3D temps réelle.

#### Chemins sans accents

D'une manière générale, éviter tous les caractères accentués (gare aux noms d'élèves) dans les chemins d'installation, dans les dossiers de sauvegarde (surtout pour Jupyter) et les noms de fichiers.
C'est aussi un excellent réflexe à avoir lorsque l'on utilise un logiciels libre "multi-plateforme" comme Python.

#### Protection Windows

```python
Si au lancement du programme d'installation de EduPython3 vous avez l'écran bleu "Windows a protégé votre ordinateur":
```

![Mdudb2xu.jpg](images/Mdudb2xu.jpg)

C'est normal ! Windows n'apprécie pas les logiciels gratuits téléchargé ailleurs que dans le microsoft store.

```python
 Cliquez sur le mal nommé "information complémentaire" puis bien sûr "le bouton exécuter quand même".
```

![Wnd2.jpg](images/Wnd2.jpg)

### Thèmes

Par défaut la configuration est choisie pour protéger les yeux de l'utilisateur.
S'il est besoin d'en changer, par exemple pour le vidéo-projecteur, il faut régler à la fois l'apparence et les couleurs avec les deux actions suivantes :

* le style : Menu Affichage -> Styles.. (penser à appuyer sur le bouton "Appliquer le style"). (Windows 10 pour un thème clair)
* le fond : Outis -> Options -> Options de l'éditeur -> Color Theme (penser à appuyer sur le bouton "Appliquer le style"). (un thème "light" pour un thème clair)

### Et sous Mac et Linux ?

Si vous souhaitez installer EduPython sur un autre système que windows, il vous faudra utiliser un émulateur windows comme Wine :[tuto pour Mac](https://download.tuxfamily.org/edupython/videos/mac/mac.html)
[tuto pour Ubuntu](http://download.tuxfamily.org/edupython/videos/ubuntu/ubuntu.html)

Si vous souhaitez simplement utiliser le module lycee pour que vos programmes s’exécutent sur votre ordinateur, vous pouvez installer une autre distribution (pyzo par exemple) installer le module lycée en tapant **>>> pip install lycee** dans votre distribution préférée de Python pour installer le module lycee

![Pip.png](images/800px-Pip.png)
