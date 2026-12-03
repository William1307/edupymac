# Installation avec conda

> Source : http://edupython.free.fr/documentation-sauvegarde/index70a5.html?title=Installation_avec_conda

## Pour installer un module avec Conda

### Avec EduPython3

Outils -> Outils -> Installer un module avec conda
Une fenêtre de dialogue s'affiche pour vous permettre d'entrer le nom du module.
Et c'est tout !

Pour les pros de conda : vous pouvez aussi faire Outils -> Outils -> Ouvrir un terminal cmd (ou cliquer l’icône dans la barre d'outils) pour pouvoir travailler avec Conda.

### Avec EduPython antérieur

* Solution 1 :

1. Aller dans Outils -> Outils -> Installer des paquets avec conda,
2. Taper le nom du module

* Solution 2 :

1. Aller dans Outils -> Outils -> Ouvrir un terminal cmd
2. conda install *(le nom du module)*

Passez à la solution 3, si vous obtenez cette erreur :

```python
Collecting package metadata (current_repodata.json): failed
CondaHTTPError: HTTP 000 CONNECTION FAILED for url <https://repo.anaconda.com/pkgs/main/win-64/current_repodata.json>
Elapsed: -
An HTTP error occurred when trying to retrieve this URL.
HTTP errors are often intermittent, and a simple retry will get you on your way.
If your current network has https://www.anaconda.com blocked, please file a support request with your network engineering team.
'https://repo.anaconda.com/pkgs/main/win-64'
```

* Solution 3 :

1. Aller dans Outils -> Outils -> Ouvrir un terminal cmd
2. conda activate base
3. conda install *(le nom du module)*
4. conda deactivate

Si vous obtenez cette erreur :

```python
CommandNotFoundError: Your shell has not been properly configured to use 'conda activate'.
If using 'conda activate' from a batch script, change your invocation to 'CALL conda.bat activate'.
```

il vous faut [activer conda](Activer_conda.md "Activer conda") et retenter une des 3 solutions précédentes
