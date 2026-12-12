from app.models.idei import Cadru, TextEcran
from app.services.aliniere import aliniaza_cadre, aliniaza_texte, beaturi_relative

BEATURI = [round(i * 0.5, 3) for i in range(81)]  # 0 … 40 s, la 0,5 s


def test_beaturi_relative() -> None:
    assert beaturi_relative([9.0, 10.2, 12.7, 31.0], 10.0, 30.0) == [0.2, 2.7]


def test_cadrele_cad_pe_beat_si_acopera_clipul() -> None:
    cadre = [
        Cadru(de_la=0, pana_la=4.8, descriere="a", miscare="m"),
        Cadru(de_la=4.8, pana_la=9.7, descriere="b", miscare="m"),
        Cadru(de_la=9.7, pana_la=38.0, descriere="c", miscare="m"),  # nu ajunge la final
    ]
    rezultat = aliniaza_cadre(cadre, BEATURI, 40)

    assert [c.descriere for c in rezultat] == ["a", "b", "c"]
    assert rezultat[0].de_la == 0 and rezultat[-1].pana_la == 40
    for a, b in zip(rezultat, rezultat[1:]):
        assert a.pana_la == b.de_la
        assert a.pana_la in BEATURI


def test_cadru_prea_scurt_se_unește_cu_vecinul() -> None:
    cadre = [
        Cadru(de_la=0, pana_la=5.0, descriere="a", miscare="m"),
        Cadru(de_la=5.0, pana_la=5.1, descriere="scurt", miscare="m"),
        Cadru(de_la=5.1, pana_la=20, descriere="c", miscare="m"),
    ]
    rezultat = aliniaza_cadre(cadre, BEATURI, 20)

    assert [c.descriere for c in rezultat] == ["a", "c"]
    assert rezultat[-1].pana_la == 20


def test_cadre_nesortate() -> None:
    cadre = [Cadru(de_la=10, pana_la=20, descriere="b", miscare="m"), Cadru(de_la=0, pana_la=10, descriere="a", miscare="m")]
    assert [c.descriere for c in aliniaza_cadre(cadre, BEATURI, 20)] == ["a", "b"]


def test_texte_pe_beat_si_in_clip() -> None:
    texte = [
        TextEcran(de_la=0.2, pana_la=4.0, text="POV"),
        TextEcran(de_la=38.9, pana_la=45.0, text="final"),
    ]
    rezultat = aliniaza_texte(texte, BEATURI, 40)

    assert rezultat[0].de_la == 0.0 and rezultat[0].pana_la == 3.8
    assert rezultat[1].de_la <= 39.0 and rezultat[1].pana_la == 40
    assert all(t.pana_la > t.de_la for t in rezultat)


def test_textele_nu_se_suprapun() -> None:
    texte = [
        TextEcran(de_la=0.0, pana_la=4.0, text="unu"),
        TextEcran(de_la=3.5, pana_la=7.5, text="doi"),
        TextEcran(de_la=3.5, pana_la=5.0, text="același început"),
    ]
    rezultat = aliniaza_texte(texte, BEATURI, 20)

    assert [t.text for t in rezultat] == ["unu", "același început"]
    for a, b in zip(rezultat, rezultat[1:]):
        assert a.pana_la <= b.de_la
