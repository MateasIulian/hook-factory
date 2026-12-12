from app.models.idei import TextEcran
from app.services.taieturi import texte_ugc
from app.services.text_fete import alege_pozitie, in_zona_sigura, suprapunere


def test_textul_ramane_unde_e_daca_nu_acopera_o_fata() -> None:
    assert alege_pozitie(0.09, [(0.35, 0.55)], 0.24) == 0.24


def test_textul_se_muta_in_prima_zona_libera() -> None:
    fata = [(0.15, 0.40)]  # fața sus, peste poziția implicită a textului
    assert suprapunere(0.24, 0.09, fata) > 0
    assert alege_pozitie(0.09, fata, 0.24) == 0.68  # jos-mijloc, deasupra interfeței TikTok


def test_niciodata_in_zona_interfetei_tiktok() -> None:
    assert not in_zona_sigura(0.78, 0.09)  # ar intra în ultimele 20%
    assert in_zona_sigura(0.68, 0.09)


def test_ugc_hook_pana_la_titlu_si_titlul_in_ultimele_2_s() -> None:
    texte = [TextEcran(de_la=0, pana_la=6, text="Am găsit hanoracul lui."), TextEcran(de_la=7.7, pana_la=10, text="vechi")]
    rezultat = texte_ugc(texte, "Irina Rimes – Să nu uiți cât te-am iubit", 10)
    assert [(t.de_la, t.pana_la, t.text) for t in rezultat] == [
        (0.0, 8.0, "Am găsit hanoracul lui."), (8.0, 10.0, "Irina Rimes – Să nu uiți cât te-am iubit")]
