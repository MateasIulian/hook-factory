from app.unelte.compara_modele import (
    granite_din_miscari,
    parametri_omni,
    parametri_seedance,
)


def test_granitele_cadrelor_multishot_vin_din_salturile_de_imagine() -> None:
    miscari = [0.01] * 210  # 21 s la pas de 0,1 s
    miscari[69], miscari[137] = 0.16, 0.16  # tăieturile reale: 6,95 s și 13,75 s
    miscari[70] = 0.15  # al doilea frame al aceleiași tăieturi nu e o graniță nouă

    assert granite_din_miscari(miscari, 3) == [0.0, 6.95, 13.75, 21.0]


def test_parametrii_din_text_cu_foaia_ca_personaj() -> None:
    seedance = parametri_seedance(["a", "b", "c"], "foaia")
    omni = parametri_omni("a", "foaia")

    assert seedance["duration"] == 21 and [s["duration"] for s in seedance["multi_prompt"]] == [7, 7, 7]
    assert seedance["references"] == [{"type": "character", "url": "foaia"}] and "keyframes" not in seedance
    assert omni["references"] == [{"type": "character", "url": "foaia"}] and "keyframes" not in omni
    assert seedance["resolution"] == omni["resolution"] == "720p" and seedance["withSoundEffects"] is False
