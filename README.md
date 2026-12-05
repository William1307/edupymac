<p align="center">
  <img src="src/edupymac/resources/edupymac.svg" alt="edupymac" width="160">
</p>

<h1 align="center">edupymac</h1>

<p align="center">
  <b>L'environnement Python du lycée, natif sur Mac.</b><br>
  Un IDE Python simple, pensé pour l'enseignement, pour macOS, dans l'esprit de
  <a href="http://edupython.free.fr/">EduPython</a>.
</p>

<p align="center">
  <a href="https://github.com/William1307/edupymac/releases/latest"><img alt="Télécharger" src="https://img.shields.io/github/v/release/William1307/edupymac?label=T%C3%A9l%C3%A9charger&style=for-the-badge&color=2f6fd0"></a>
</p>

<p align="center">
  <a href="https://github.com/William1307/edupymac/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/William1307/edupymac/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="macOS Apple Silicon" src="https://img.shields.io/badge/macOS-Apple%20Silicon-black?logo=apple">
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-ffd43b?logo=python&logoColor=white">
  <a href="LICENSE"><img alt="GPL-3.0-or-later" src="https://img.shields.io/badge/licence-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <img src="docs/images/screenshot.png" alt="edupymac : l'éditeur, la console Python et la barre d'outils d'EduPython" width="860">
</p>

EduPython est l'IDE Python utilisé dans les lycées français, mais il ne fonctionne que sous Windows.
edupymac apporte la même fenêtre sur Mac : la même disposition, la même barre d'outils et les mêmes
menus en français, en natif sur les puces Apple silicon. Les menus se trouvent dans la barre de menus
du Mac, et le thème suit le mode clair ou sombre de macOS.

## Pourquoi edupymac ?

J'adore EduPython. Il est simple et facile à prendre en main, et pourtant il a tout ce
qu'il faut pour apprendre Python : un éditeur clair, une console, un débogueur, et les
bibliothèques du lycée déjà installées. On l'ouvre et on code, sans rien configurer.
Mais il ne fonctionne que sous Windows. edupymac l'apporte aux Mac à puce Apple, en
natif, pour que les élèves sur Mac aient le même outil que leur classe.

## Installation

1. Téléchargez **`edupymac-<version>.dmg`** depuis la
   [dernière version](https://github.com/William1307/edupymac/releases/latest).
2. Ouvrez le DMG et glissez **edupymac** dans **Applications**.
3. Le premier lancement est bloqué, car l'application n'est pas notariée par Apple.
   Ouvrez-la une fois, puis allez dans **Réglages Système → Confidentialité et sécurité** et cliquez sur
   **Ouvrir quand même**. Ou exécutez cette commande dans le Terminal :
   ```sh
   xattr -dr com.apple.quarantine /Applications/edupymac.app
   ```

Il faut un Mac équipé d'une puce Apple silicon (M1 ou plus récente). Python est inclus : il n'y a
rien d'autre à installer.

## Ce qu'il contient

- **Un éditeur** : coloration syntaxique Python, complétion à la frappe, indications de signature, pliage du code,
  recherche et remplacement, et les modèles « Lycée / Python / Tortue ».
- **Exécuter et déboguer** : Exécuter (⌘R), Déboguer (F9), pas à pas, points d'arrêt, Exécuter jusqu'au curseur,
  avec les panneaux Pile d'appels, Variables et Surveillances. Le programme peut être exécuté même avant d'être enregistré.
- **Une console Python** : historique, complétion et emplacements d'erreur cliquables.
- **Des bibliothèques prêtes pour le lycée** : `lycee`, numpy, matplotlib, scipy, sympy, pandas, Pillow,
  scikit-learn, OpenCV, pygame, folium, PyOpenGL, pyserial, MySQL Connector, tkinter et turtle. Ajoutez d'autres modules depuis Outils → Installation d'un nouveau module.
- **Outils** : DB Browser for SQLite et Jupyter, depuis le menu Outils.
- **Apprentissage** : programmes d'exemple et aide pour le module `lycee`.

## Développement

Nécessite [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run python -m edupymac   # lancer l'IDE
uv run pytest               # tests (sans affichage)
uv run ruff check . && uv run ruff format .
```

### Créer l'application

```sh
scripts/package_macos.sh    # → dist/edupymac-<version>.dmg
```

Le script crée l'application avec [Briefcase](https://briefcase.readthedocs.io/). Les programmes des élèves
s'exécutent avec un second Python autonome, embarqué dans l'application, car le Python de Briefcase ne contient
pas tkinter (turtle). L'application est signée en mode ad hoc, uniquement pour les puces Apple silicon.

### Organisation

- `src/edupymac/actions.py` : l'arborescence des menus en français et leurs raccourcis, déclarés sous forme de données.
  Chaque action a un identifiant stable, par exemple `window.commands["run"]`.
- `src/edupymac/main_window.py` : la fenêtre principale, les panneaux, la barre d'outils et le câblage des menus.
- `src/edupymac/settings.py` : les réglages conservés (disposition, taille de police, fichiers récents).
- `docs/reference.md` : ce que fait EduPython, la référence pour le comportement et la formulation.

## Licence

GPL-3.0-or-later (voir [`LICENSE`](LICENSE)), comme l'exigent PyQt6 et QScintilla.
Les icônes de la barre d'outils proviennent du jeu Material de PyScripter, sous licence MIT.

> edupymac est un projet indépendant. Il n'est pas affilié à EduPython (Vincent Maille) ni à PyScripter,
> dont les idées l'ont inspiré.
