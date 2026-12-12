import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from app.models.idei import TextEcran
from app.models.montaj import CadruMontaj
from app.services.grafica import genereaza_placeholder, randeaza_eticheta_ai, randeaza_text
from app.services.montaj import POZITIE_ETICHETA, construieste_filtru, lungimi_segmente, monteaza
from app.services.presete import PRESETE

PRESET = PRESETE["cinematic"]


def cadre_test(limite: list[float]) -> list[CadruMontaj]:
    return [CadruMontaj(imagine=Path(f"c{i}.png"), de_la=a, pana_la=b) for i, (a, b) in enumerate(zip(limite, limite[1:]))]


def test_tranzitiile_sunt_centrate_pe_granite() -> None:
    limite = [0.0, 2.5, 5.0, 8.0]
    T = 0.5
    lungimi = lungimi_segmente(cadre_test(limite), T)

    assert sum(lungimi) - (len(lungimi) - 1) * T == pytest.approx(8.0)
    offset = 0.0
    for k in range(1, len(lungimi)):
        offset += lungimi[k - 1] - T
        assert offset == pytest.approx(limite[k] - T / 2)


def test_un_singur_cadru() -> None:
    assert lungimi_segmente(cadre_test([0.0, 20.0]), 0.5) == [20.0]


def test_filtrul_are_toate_piesele() -> None:
    texte = [TextEcran(de_la=0.5, pana_la=3, text="a"), TextEcran(de_la=5, pana_la=7, text="b")]
    filtru = construieste_filtru(cadre_test([0, 2.5, 5, 8]), texte, PRESET, 8.0)

    assert filtru.count("zoompan=") == 3
    assert filtru.count("xfade=transition=fade") == 2
    assert "offset=2.250" in filtru and "offset=4.750" in filtru
    assert PRESET.grading in filtru
    assert "enable='between(t,0.500,3.000)'" in filtru
    assert f"overlay=x={POZITIE_ETICHETA[0]}:y={POZITIE_ETICHETA[1]}" in filtru
    assert "[6:a]atrim=duration=8.000" in filtru  # 3 cadre + 2 texte + AI → audio e intrarea 6
    assert filtru.endswith("[audio]")


def test_grafica(tmp_path: Path) -> None:
    text = randeaza_text("POV: un text destul de lung ca să treacă pe două rânduri", PRESET.text, tmp_path / "t.png")
    ai = randeaza_eticheta_ai(tmp_path / "ai.png", PRESET.text.font)
    ph = genereaza_placeholder(1, "descriere", PRESET.text.font, tmp_path / "p.png")

    with Image.open(text) as img:
        assert img.mode == "RGBA" and img.height > PRESET.text.marime * 2  # minimum două rânduri
        assert img.getpixel((0, 0))[3] == 0  # fundal transparent
    with Image.open(ai) as img:
        assert img.mode == "RGBA"
    with Image.open(ph) as img:
        assert img.size == (1080, 1920)


def ffprobe(cale: Path) -> dict:
    iesire = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
         "-of", "json", str(cale)],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(iesire)


def test_montaj_real(tmp_path: Path, metronom_mp3: Path) -> None:
    imagini = [genereaza_placeholder(i, "test", PRESET.text.font, tmp_path / f"c{i}.png") for i in (1, 2)]
    cadre = [
        CadruMontaj(imagine=imagini[0], de_la=0, pana_la=1.5),
        CadruMontaj(imagine=imagini[1], de_la=1.5, pana_la=3.0),
    ]
    texte = [TextEcran(de_la=0.2, pana_la=2.5, text="POV: test ăîșțâ")]

    iesire = monteaza(cadre, texte, metronom_mp3, 2.0, 3.0, PRESET, tmp_path / "clip.mp4")

    info = ffprobe(iesire)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (video["width"], video["height"], video["r_frame_rate"]) == (1080, 1920, "30/1")
    assert any(s["codec_type"] == "audio" for s in info["streams"])
    assert float(info["format"]["duration"]) == pytest.approx(3.0, abs=0.05)

    cadru = tmp_path / "cadru.png"
    subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.0", "-i", str(iesire), "-frames:v", "1", str(cadru)], check=True)
    with Image.open(cadru) as img:
        x, y = POZITIE_ETICHETA
        zona = img.convert("L").crop((x, y, x + 120, y + 64))  # eticheta „AI”: text alb pe fundal închis
        assert zona.getextrema()[1] > 200
