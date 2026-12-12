import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from app.models.idei import TextEcran
from app.models.montaj import CadruMontaj
from app.services.grafica import (
    _randuri,
    genereaza_placeholder,
    randeaza_eticheta_ai,
    randeaza_text,
)
from app.services.montaj import (
    POZITIE_ETICHETA,
    cadre_video_segmente,
    construieste_filtru,
    lungimi_segmente,
    monteaza,
)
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
    assert "xfade" not in filtru and "[v0][v1][v2]concat=n=3:v=1:a=0[legat]" in filtru  # tăieturi seci
    imagine = filtru.split("[graded]")[0]
    assert "fade=t=in" not in imagine and "fade=t=out:st=7.000:d=1.000" in imagine  # doar fade-ul final
    assert "tpad=stop_mode=add" not in filtru  # imaginea ține până la final
    assert PRESET.grading in filtru
    assert "enable='between(t,0.500,3.000)'" in filtru
    assert f"overlay=x={POZITIE_ETICHETA[0]}:y={POZITIE_ETICHETA[1]}" in filtru
    assert "[6:a]atrim=duration=8.000" in filtru  # 3 cadre + 2 texte + AI → audio e intrarea 6
    assert filtru.endswith("[audio]")


def test_finalul_negru_cand_imaginea_se_termina_mai_devreme() -> None:
    filtru = construieste_filtru(cadre_test([0, 2.5, 5, 7]), [], PRESET, 8.0)

    assert "fade=t=out:st=6.000:d=1.000,tpad=stop_mode=add:stop_duration=1.000:color=black,trim=duration=8.000" in filtru


def test_tranzitiile_xfade_raman_disponibile() -> None:
    cu_fade = PRESET.model_copy(update={"tranzitie": "fade", "durata_tranzitie": 0.5})
    filtru = construieste_filtru(cadre_test([0, 2.5, 5, 8]), [], cu_fade, 8.0)

    assert filtru.count("xfade=transition=fade") == 2
    assert "offset=2.250" in filtru and "offset=4.750" in filtru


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


# Opțiunile motorului de montaj (tăieturi seci, cameră în mână, text în cutie cu pop),
# testate pe un preset derivat, fără să fie legate de vreun format.
UGC = PRESET.model_copy(
    update={
        "nume": "test_taieturi",
        "tranzitie": "none",
        "durata_tranzitie": 0.0,
        "miscari": ["zoom_in", "mana"],
        "grading": "eq=contrast=1.03",
        "text": PRESET.text.model_copy(
            update={"font": "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "index_font": 0, "umbra": False,
                    "animatie": "pop", "fundal": (255, 255, 255, 245), "culoare": (0, 0, 0)}
        ),
    }
)


def test_cadre_video_fara_deriva() -> None:
    lungimi = [1.928, 1.927, 1.95, 2.415, 1.927, 1.951, 2.902, 1.928, 3.072]
    cadre = cadre_video_segmente(lungimi)
    assert sum(cadre) == round(sum(lungimi) * 30)


def test_filtrul_ugc_taieturi_seci_si_pop() -> None:
    texte = [TextEcran(de_la=0.0, pana_la=2.5, text="POV: test")]
    filtru = construieste_filtru(cadre_test([0, 1.5, 3.0, 5.0]), texte, UGC, 5.0)

    assert "xfade" not in filtru
    assert "[v0][v1][v2]concat=n=3:v=1:a=0[legat]" in filtru
    assert "sin(on*0.31)" in filtru  # mișcarea „cameră în mână”
    assert "eval=frame" in filtru and "pow(" in filtru  # animația pop
    assert UGC.grading in filtru and "vignette" not in filtru


def test_text_in_cutie(tmp_path: Path) -> None:
    cale = randeaza_text("POV: ți-ai uitat cheile în casă", UGC.text, tmp_path / "t.png")
    with Image.open(cale) as img:
        assert img.getpixel((img.width // 2, 20))[3] > 200  # cutia albă, sus, pe mijloc
        assert img.getpixel((0, img.height // 2))[3] == 0  # marginile rămân transparente


def test_montaj_real_ugc(tmp_path: Path, metronom_mp3: Path) -> None:
    imagini = [genereaza_placeholder(i, "test", UGC.text.font, tmp_path / f"c{i}.png") for i in (1, 2, 3)]
    cadre = [CadruMontaj(imagine=img, de_la=a, pana_la=b) for img, (a, b) in zip(imagini, [(0, 1), (1, 2.2), (2.2, 3)], strict=True)]
    iesire = monteaza(cadre, [TextEcran(de_la=0.1, pana_la=2.0, text="POV: test")], metronom_mp3, 1.0, 3.0, UGC, tmp_path / "u.mp4")

    assert float(ffprobe(iesire)["format"]["duration"]) == pytest.approx(3.0, abs=0.05)


def test_cinematic_miscare_lina_si_vizibila() -> None:
    filtru = construieste_filtru(cadre_test([0, 5, 10]), [], PRESET, 10.0)
    assert "*(3-2*" in filtru  # smoothstep
    assert "1+0.14*" in filtru  # zoom de 14% pe cadru


def test_text_elegant_cu_umbra(tmp_path: Path) -> None:
    assert PRESET.text.umbra and PRESET.text.contur == 0 and PRESET.text.durata_fade >= 0.8
    cale = randeaza_text("Poate azi sun eu.", PRESET.text, tmp_path / "t.png")
    with Image.open(cale) as img:
        alfa = img.getchannel("A")
        histograma = alfa.histogram()
        assert sum(histograma[1:200]) > 500  # pixelii semitransparenți ai umbrei estompate



def test_montaj_din_video(tmp_path: Path, metronom_mp3: Path) -> None:
    """Tăieturile din video: momente diferite ale aceluiași video, plus un video mai scurt decât tăietura."""
    video = tmp_path / "plan_01.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=720x1280:rate=24:duration=5",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    scurt = tmp_path / "plan_02.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=720x1280:rate=24:duration=1",
                    "-pix_fmt", "yuv420p", str(scurt)], check=True)
    cadre = [
        CadruMontaj(imagine=video, de_la=0, pana_la=1.5, inceput_sursa=0.0),
        CadruMontaj(imagine=scurt, de_la=1.5, pana_la=3.0),  # 1 s de video pentru 1,5 s: ultimul cadru se ține
        CadruMontaj(imagine=video, de_la=3.0, pana_la=4.0, inceput_sursa=3.5),
    ]
    filtru = construieste_filtru(cadre, [], PRESET, 4.0)
    assert "zoompan" not in filtru and "force_original_aspect_ratio=increase" in filtru

    iesire = monteaza(cadre, [], metronom_mp3, 0.0, 4.0, PRESET, tmp_path / "film.mp4")

    info = ffprobe(iesire)
    video_info = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (video_info["width"], video_info["height"], video_info["r_frame_rate"]) == (1080, 1920, "30/1")
    assert float(info["format"]["duration"]) == pytest.approx(4.0, abs=0.05)


def test_ambianta_sub_muzica(metronom_mp3: Path, tmp_path: Path) -> None:
    from app.models.montaj import PistaAmbianta

    ploaie = tmp_path / "ploaie.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anoisesrc=d=3:c=pink", str(ploaie)], check=True)
    pista = PistaAmbianta(fisier=ploaie, de_la=0.5, pana_la=2.5, volum=0.2, fade_out=1.0)
    filtru = construieste_filtru(cadre_test([0, 1.5, 3.0]), [], PRESET, 3.0, [pista])

    assert "adelay=500:all=1" in filtru and "volume=0.200" in filtru  # intră la 0,5 s, sub muzică
    assert "afade=t=out:st=1.000:d=1.00" in filtru  # se stinge până la 2,5 s
    assert "amix=inputs=2:normalize=0:duration=first[audio]" in filtru

    cadre = [CadruMontaj(imagine=genereaza_placeholder(i, "x", PRESET.text.font, tmp_path / f"p{i}.png"), de_la=a, pana_la=b)
             for i, (a, b) in enumerate([(0, 1.5), (1.5, 3.0)])]
    iesire = monteaza(cadre, [], metronom_mp3, 0.0, 3.0, PRESET, tmp_path / "clip.mp4", [pista])
    assert float(ffprobe(iesire)["format"]["duration"]) == pytest.approx(3.0, abs=0.05)


def test_ugc_fara_film_look_si_text_tiktok(tmp_path: Path) -> None:
    ugc = PRESETE["ugc"]
    filtru = construieste_filtru(cadre_test([0, 7, 13, 20]), [TextEcran(de_la=0, pana_la=2.5, text="POV: test")], ugc, 20.0)
    imagine = filtru.split("[graded]")[0]

    assert all(x not in imagine for x in ("curves", "vignette", "noise", "blend", "fade=t=out"))  # imaginea ca de telefon
    assert "xfade" not in filtru  # tăieturi seci
    text = randeaza_text("POV: prietena ta zice că pleacă devreme de la petrecere și e ora 4", ugc.text, tmp_path / "t.png")
    with Image.open(text) as img:
        assert img.height <= 2 * int(ugc.text.marime * 1.3) + 2 * ugc.text.contur  # maximum 2 rânduri


def test_textul_pastreaza_rupturile_de_rand_scrise() -> None:
    assert _randuri("Comentariu: „prea mult”.\nEu, noaptea, cu ochelari de soare:", 48) == [
        "Comentariu: „prea mult”.",
        "Eu, noaptea, cu ochelari de soare:",
    ]
