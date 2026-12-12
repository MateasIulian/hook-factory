import pytest

from app.models.piesa import AnalizaAudio, Vers
from app.services.fragment import (
    FragmentImposibil,
    candidati_fragment,
    moment_cheie,
    versuri_in_fragment,
)


def analiza_cu_refren(durata: float = 120.0, refren: tuple[float, float] = (60.0, 80.0)) -> AnalizaAudio:
    """Energie 0.3 peste tot, 1.0 în „refren”; beat-uri la fiecare 0,5 s, decalate cu 0,1 s."""
    pas = 0.5
    energie = [1.0 if refren[0] <= i * pas < refren[1] else 0.3 for i in range(int(durata / pas))]
    beaturi = [round(0.1 + i * 0.5, 3) for i in range(int(durata / 0.5))]
    return AnalizaAudio(durata=durata, bpm=120, beaturi=beaturi, pas_energie=pas, energie=energie)


def test_primul_candidat_e_refrenul() -> None:
    candidati = candidati_fragment(analiza_cu_refren(), 20)

    assert candidati[0].start == pytest.approx(60.1, abs=0.3)
    assert candidati[0].energie_medie == pytest.approx(1.0, abs=0.05)


@pytest.mark.parametrize("durata", [20, 40, 60])
def test_candidati_valizi(durata: int) -> None:
    analiza = analiza_cu_refren(durata=200, refren=(100, 130))
    candidati = candidati_fragment(analiza, durata)

    assert len(candidati) == 3
    for c in candidati:
        assert c.final - c.start == pytest.approx(durata)
        assert c.start >= 0 and c.final <= analiza.durata
        assert c.start in analiza.beaturi
    energii = [c.energie_medie for c in candidati]
    assert energii == sorted(energii, reverse=True)
    starturi = sorted(c.start for c in candidati)
    assert all(b - a >= durata / 2 for a, b in zip(starturi, starturi[1:]))


def test_piesa_prea_scurta() -> None:
    with pytest.raises(FragmentImposibil):
        candidati_fragment(analiza_cu_refren(durata=30, refren=(10, 20)), 40)


def test_piesa_exact_cat_durata() -> None:
    candidati = candidati_fragment(analiza_cu_refren(durata=20, refren=(5, 10)), 20)

    assert len(candidati) == 1
    assert candidati[0].start == pytest.approx(0, abs=0.2)
    assert candidati[0].final <= 20.2


def test_piesa_scurta_da_mai_putini_candidati() -> None:
    """În 120 s încap doar două ferestre de 60 s distanțate cu cel puțin 30 s."""
    assert len(candidati_fragment(analiza_cu_refren(), 60)) == 2


def test_momentul_cheie_e_saltul_de_energie() -> None:
    # „refrenul” intră la 70 s: într-un fragment 60–80 s, momentul-cheie e la ~10 s de la început
    analiza = analiza_cu_refren(durata=200, refren=(70, 100))

    assert moment_cheie(analiza, 60.1, 20) == pytest.approx(9.9, abs=0.6)
    assert all(0 <= c.moment_cheie <= 20 for c in candidati_fragment(analiza, 20))


def test_versuri_in_fragment() -> None:
    versuri = [Vers(de_la=50, pana_la=58, text="înainte"), Vers(de_la=58, pana_la=62, text="peste margine"),
               Vers(de_la=65, pana_la=70, text="înăuntru"), Vers(de_la=79, pana_la=85, text="la final"),
               Vers(de_la=90, pana_la=95, text="după")]

    rezultat = versuri_in_fragment(versuri, 60.0, 80.0)

    assert [(v.de_la, v.pana_la, v.text) for v in rezultat] == [
        (0.0, 2.0, "peste margine"), (5.0, 10.0, "înăuntru"), (19.0, 20.0, "la final")]
