from edupymac.learning.lycee_reference import LYCEE_FUNCTIONS, LYCEE_VERSION, LyceeFunction

EXPECTED = {
    "pgcd", "moyenne", "mediane", "quartile", "decile", "variance", "ecartype",
    "compte", "histop", "baton", "barre", "randint", "cosD", "ajustement_affine",
    "normalFRep", "invNorm", "tirageBinomial", "CSV2liste", "liste2CSV",
    "fich2chaine", "chaine2fich", "vecteur", "norme", "affiche_poly", "demande",
    "texte_demande", "ECC", "FCC", "polygoneECC", "polygoneFCC", "centres",
}  # fmt: skip


def test_version_recorded():
    assert LYCEE_VERSION and LYCEE_VERSION[0].isdigit()


def test_names_unique_and_fields_non_empty():
    names = [f.name for f in LYCEE_FUNCTIONS]
    assert len(names) == len(set(names))
    for f in LYCEE_FUNCTIONS:
        assert isinstance(f, LyceeFunction)
        assert f.name and f.signature and f.description and f.example
        assert f.signature.startswith(f.name + "(")


def test_covers_the_public_functions():
    assert EXPECTED <= {f.name for f in LYCEE_FUNCTIONS}
    assert len(LYCEE_FUNCTIONS) >= 60


def test_examples_are_valid_python():
    for f in LYCEE_FUNCTIONS:
        compile(f.example, f.name, "exec")
