# Installer un module avec pip

> Source : http://edupython.free.fr/documentation-sauvegarde/index8570.html?title=Installer_un_module_avec_pip

## Pour installer un module avec Pip

### Avec EduPython3

Outils -> Outils -> Installer un module avec Pip
Une fenêtre de dialogue s'affiche pour vous permettre d'entrer le nom du module.
Et c'est tout !

Pour les pros de Pip: vous pouvez aussi faire Outils -> Outils -> Ouvrir un terminal cmd (ou cliquer l’icône dans la barre d'outils) pour pouvoir travailler avec Pip.

### Avec EduPython antérieur

* Solution 1 :

1. Aller dans Outils -> Outils -> Installer des paquets avec pip
2. Taper le nom du module

* Solution 2 :

1. Aller dans Outils -> Outils -> Ouvrir un terminal cmd
2. pip install *(le nom du module)*

Si vous obtenez cette erreur,

```python
WARNING: pip is configured with locations that require TLS/SSL, however the ssl module in Python is not available.
WARNING: Retrying (Retry(total=4, connect=None, read=None, redirect=None, status=None)) after connection broken by 'SSLError("Can't connect to HTTPS URL because the SSL module is not available.")': /simple/sympy/
Could not fetch URL https://pypi.org/simple/sympy/: There was a problem confirming the ssl certificate: HTTPSConnectionPool(host='pypi.org', port=443): Max retries exceeded with url: /simple/sympy/ (Caused by SSLError("Can't connect to HTTPS URL because the SSL module is not available.")) - skipping
ERROR: Could not find a version that satisfies the requirement sympy (from versions: none)
ERROR: No matching distribution found for (votre module)
```

Passez à la solution 3

![](images/300px-Pip1.png)

erreur pip

* Solution 3 :

1. Aller dans Outils -> Outils -> Ouvrir un terminal cmd
2. conda activate base
3. pip install *(le nom du module)*
4. conda deactivate

Si vous obtenez cette erreur :

```python
CommandNotFoundError: Your shell has not been properly configured to use 'conda activate'.
If using 'conda activate' from a batch script, change your invocation to 'CALL conda.bat activate'.
```

il vous faut [activer conda](Activer_conda.md "Activer conda") et retenter une des 3 solutions précédentes
