"""Controlul de calitate automat după generarea video.

Din fiecare plan se extrag 3 cadre (din partea folosită în montaj) și, ca referință, imaginea de start
din storyboard. Claude le deschide și caută defectele tipice ale video-ului generat (mâini, degete, fețe,
obiecte care apar, dispar sau se dublează) și continuitatea accesoriilor între planuri. Pentru planurile
cu defecte vizibile scrie un prompt video corectat. Regenerarea se face o singură dată pe plan și doar
după aprobare, cu costul arătat înainte (`film.regenereaza_dupa_control`).
"""

import logging
import subprocess
from pathlib import Path

from app.config import setari
from app.models.control import AlegeriVariante, RaportControl, VerdictPlan
from app.models.idei import IdeeSalvata
from app.services.claude import EroareClaude, Optiuni, cere_structurat
from app.services.clip import miscari_surse, momente_in_plan

log = logging.getLogger(__name__)

MARGINE = 0.15  # secunde: cadrele se iau puțin înăuntrul ferestrei folosite
DIR_CONTROL = "control"

SISTEM_CONTROL = """Ești supervizor de calitate pentru planurile video generate de AI ale unui videoclip cu aspect de film realist.
Pentru fiecare plan primești imaginea de start (din storyboard) și 3 cadre din video, din partea folosită în montaj.
Deschide FIECARE imagine cu Read și uită-te atent la ea, la rezoluție completă.

Cauți:
- mâini și degete: număr greșit, degete contopite, prea lungi sau răsucite, mâini care se topesc în obiecte;
- fețe deformate, asimetrice, topite sau care își schimbă identitatea între cadre;
- corpuri și membre imposibile;
- obiecte care apar sau dispar între cadrele aceluiași plan;
- dubluri: două perechi de ochelari, două pălării, același obiect la doi oameni deodată;
- continuitatea accesoriilor și a hainelor față de descrierea planului și față de celelalte planuri (cine poartă
  ochelarii, pălăria, bandana; după ce un obiect trece de la un personaj la altul, nu mai apare la primul).

Nu sunt defecte: grain-ul, blur-ul de mișcare, profunzimea de câmp mică, lumina stilizată, figuranții neclari din fundal.

Pui `regenerare: true` doar pentru defecte pe care un om le vede la o vizionare normală pe telefon.
Pentru fiecare plan marcat scrii `prompt_corectat`: promptul video nou, în engleză, pornind de la cel folosit,
care evită cauza: mâinile mai departe de cameră, fără manipularea obiectelor mici, starea accesoriilor spusă explicit
(ex. "he is NOT wearing sunglasses; the sunglasses are on her face"), acțiunea din corp, cap și față.
Dacă defectul e deja în imaginea de start, pui `in_imaginea_de_start: true` (un video nou care pornește de la ea
nu l-ar repara). În `defecte` treci tot ce ai văzut, și ce e minor (cu `vizibil: false`).
Întoarce câte un verdict pentru fiecare plan, în ordine."""


def ferestre_folosite(salvata: IdeeSalvata, surse: list[Path]) -> dict[int, tuple[float, float]]:
    """Planul → partea din video-ul lui care apare în montaj (de la prima fereastră la ultima)."""
    ferestre: dict[int, tuple[float, float]] = {}
    momente = momente_in_plan(salvata.idee.cadre, miscari_surse(surse))
    for cadru, start in zip(salvata.idee.cadre, momente, strict=True):
        final = start + cadru.pana_la - cadru.de_la
        vechi = ferestre.get(cadru.plan, (start, final))
        ferestre[cadru.plan] = (min(vechi[0], start), max(vechi[1], final))
    return ferestre


def momente_control(start: float, final: float, numar: int = 3) -> list[float]:
    """`numar` momente egal distanțate în fereastră, de la început la final (implicit: început, mijloc, final)."""
    a, b = start + MARGINE, max(final - MARGINE, start)
    return [round(a + (b - a) * i / (numar - 1), 2) for i in range(numar)]


def extrage_cadru(video: Path, moment: float, destinatie: Path) -> Path:
    proces = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-ss", f"{moment:.3f}", "-i", str(video), "-frames:v", "1", "-q:v", "2",
         str(destinatie)],
        capture_output=True, text=True,
    )
    if proces.returncode != 0 or not destinatie.is_file():
        raise EroareClaude(f"Nu pot extrage cadrul {moment:.2f} s din {video.name}: {proces.stderr[-200:]}")
    return destinatie


def pregateste_cadre(
    salvata: IdeeSalvata, surse: list[Path], imagini_start: dict[int, Path], folder: Path
) -> dict[int, list[tuple[str, Path]]]:
    """Planul → [(eticheta, imaginea)]: imaginea de start, apoi cele 3 cadre din video, toate în `folder`."""
    folder.mkdir(parents=True, exist_ok=True)
    cadre: dict[int, list[tuple[str, Path]]] = {}
    for plan, (start, final) in sorted(ferestre_folosite(salvata, surse).items()):
        lista: list[tuple[str, Path]] = []
        if (imagine := imagini_start.get(plan)) and imagine.is_file():
            copie = folder / f"plan_{plan:02d}_start{imagine.suffix}"
            copie.write_bytes(imagine.read_bytes())
            lista.append(("start (storyboard)", copie))
        for k, moment in enumerate(momente_control(start, final), start=1):
            cale = extrage_cadru(surse[plan - 1], moment, folder / f"plan_{plan:02d}_{k}.jpg")
            lista.append((f"{k} (video, {moment:.1f} s)", cale))
        cadre[plan] = lista
    return cadre


def cerere_control(salvata: IdeeSalvata, prompturi: list[str], cadre: dict[int, list[tuple[str, Path]]]) -> str:
    idee = salvata.idee
    linii = [f"Clipul „{idee.titlu}”: {idee.rezumat}", f"Personaj (identitate și haine de bază): {idee.personaj}", ""]
    for plan, imagini in cadre.items():
        p = idee.planuri[plan - 1]
        taieturi = [f"{c.de_la:.1f}–{c.pana_la:.1f} s" for c in idee.cadre if c.plan == plan]
        linii += [
            f"PLANUL {plan} (în clip la {', '.join(taieturi)})",
            f"  Descriere (imaginea de start): {p.descriere}",
            f"  Acțiune: {p.miscare}",
            f"  Promptul video folosit: {prompturi[plan - 1] if plan <= len(prompturi) else p.miscare}",
            *[f"  Cadrul {eticheta}: {cale}" for eticheta, cale in imagini],
            "",
        ]
    linii.append("Verifică fiecare plan și continuitatea dintre planuri. Întoarce verdictele în `planuri`.")
    return "\n".join(linii)


def optiuni_control(folder: Path) -> Optiuni:
    s = setari()
    return Optiuni(
        model=s.model_control, effort=s.effort_control, tools="Read", permise=["Read"],
        directoare=[str(folder.resolve())], timeout_s=s.timeout_control_s,
    )


def controleaza(
    salvata: IdeeSalvata, surse: list[Path], imagini_start: dict[int, Path], prompturi: list[str], folder: Path
) -> RaportControl:
    """Extrage cadrele în `folder`/control, cere verdictul lui Claude și îl salvează lângă ele."""
    dir_control = folder / DIR_CONTROL
    cadre = pregateste_cadre(salvata, surse, imagini_start, dir_control)
    raport = cere_structurat(SISTEM_CONTROL, cerere_control(salvata, prompturi, cadre), RaportControl, optiuni_control(dir_control))
    (dir_control / "raport.json").write_text(raport.model_dump_json(indent=2), encoding="utf-8")
    marcate = [v.plan for v in raport.planuri if v.regenerare]
    log.info("Control de calitate „%s”: de regenerat %s", salvata.idee.titlu, marcate or "nimic")
    return raport


SISTEM_VARIANTE = """Ești director de imagine și supervizor de calitate pentru un videoclip cu aspect de film realist.
Pentru fiecare plan primești mai multe variante ale imaginii de start (devine primul cadru al unui video generat)
și imaginea de referință a personajului. Deschide FIECARE imagine cu Read și uită-te atent, la rezoluție completă.

Pe fiecare plan alegi varianta cea mai bună, după criteriile astea, în ordine:
1. fără defecte: mâini, degete, fețe, corpuri, obiecte dublate, imposibile sau care plutesc fără motiv;
2. continuitate: aceeași persoană ca în referință (față, păr, haine) și aceleași haine și accesorii ca în variantele
   alese la celelalte planuri;
3. respectă descrierea planului: încadrare, acțiune, lumină, decor;
4. realism de film: lumină din surse reale, piele reală, compoziție naturală; nu pozează, nu privește în cameră;
5. bună pentru video: lasă loc mișcării descrise, fără detalii fine aproape de cameră care se deformează ușor.
Scrie motivul pe scurt, în română, și ce defecte rămân în varianta aleasă ("" dacă e curată).
Întoarce câte o alegere pentru fiecare plan, în ordine."""


def cerere_variante(
    salvata: IdeeSalvata, variante: dict[int, list[Path]], referinta: Path | None, descrieri: dict[int, str] | None = None
) -> str:
    """`descrieri`: textul fiecărei imagini, în locul planurilor ideii (ex. imaginile-cheie ale unui film legat)."""
    idee = salvata.idee
    linii = [f"Clipul „{idee.titlu}”: {idee.rezumat}", f"Personaj: {idee.personaj}"]
    if referinta:
        linii.append(f"Referința personajului: {referinta}")
    linii.append("")
    for plan, imagini in sorted(variante.items()):
        if descrieri:
            antet = [f"IMAGINEA {plan}", f"  Descriere: {descrieri[plan]}"]
        else:
            p = idee.planuri[plan - 1]
            antet = [f"PLANUL {plan}", f"  Descriere: {p.descriere}", f"  Acțiunea din video: {p.miscare}"]
        linii += [*antet, *[f"  Varianta {k}: {cale}" for k, cale in enumerate(imagini, start=1)], ""]
    linii.append("Alege varianta cea mai bună pe fiecare plan, în `alegeri`.")
    return "\n".join(linii)


def alege_variante(
    salvata: IdeeSalvata,
    variante: dict[int, list[Path]],
    referinta: Path | None,
    folder: Path,
    descrieri: dict[int, str] | None = None,
) -> dict[int, int]:
    """Planul (sau imaginea) → numărul variantei alese (de la 1). Dacă alegerea eșuează, rămâne prima variantă."""
    try:
        raspuns = cere_structurat(
            SISTEM_VARIANTE, cerere_variante(salvata, variante, referinta, descrieri), AlegeriVariante,
            optiuni_control(folder),
        )
    except EroareClaude:
        log.exception("Alegerea variantelor a eșuat; păstrez prima variantă pe fiecare plan.")
        return {plan: 1 for plan in variante}
    (folder / "alegere_variante.json").write_text(raspuns.model_dump_json(indent=2), encoding="utf-8")
    alese = {plan: 1 for plan in variante}
    for alegere in raspuns.alegeri:
        if alegere.plan in variante and 1 <= alegere.varianta <= len(variante[alegere.plan]):
            alese[alegere.plan] = alegere.varianta
            log.info("Planul %d: varianta %d (%s)", alegere.plan, alegere.varianta, alegere.motiv)
    return alese


SISTEM_PERSONAJ = """Ești supervizor de calitate. Alegi fotografia de referință a personajului unui videoclip realist,
făcută după ghidul Magnific „Character Pipeline” (persoană obișnuită). Deschide FIECARE imagine cu Read.
Verifici onest, pe fiecare variantă:
1. e o fotografie, nu un render: perete aproape în spate, blitz direct, umbră tare pe perete, nimic altceva în cadru;
2. fața e reală (pori, asimetrie), fără nas strâmb, gură ciudată, dinți în plus sau ochi diferiți;
3. proporții naturale de corp, mâini și degete corecte;
4. înfățișarea și hainele corespund descrierii;
5. nimic nu strălucește; persoana e adultă și nu seamănă cu o vedetă.
Alege varianta care trece cele mai multe linii (`plan` = 0). În `motiv` spune ce linii trec și ce nu."""


def alege_personaj(salvata: IdeeSalvata, variante: list[Path], folder: Path) -> int:
    """Numărul fotografiei de personaj alese (de la 1); dacă alegerea eșuează, prima."""
    mesaj = "\n".join([
        f"Personaj: {salvata.idee.personaj}",
        *[f"Varianta {k}: {cale}" for k, cale in enumerate(variante, start=1)],
        "Alege varianta cea mai bună, ca singur element în `alegeri`.",
    ])
    try:
        raspuns = cere_structurat(SISTEM_PERSONAJ, mesaj, AlegeriVariante, optiuni_control(folder))
    except EroareClaude:
        log.exception("Alegerea personajului a eșuat; păstrez prima variantă.")
        return 1
    (folder / "alegere_personaj.json").write_text(raspuns.model_dump_json(indent=2), encoding="utf-8")
    alegere = next((a for a in raspuns.alegeri if 1 <= a.varianta <= len(variante)), None)
    if alegere is None:
        return 1
    log.info("Personaj: varianta %d (%s)", alegere.varianta, alegere.motiv)
    return alegere.varianta


CADRE_CONTROL_LEGAT = 5  # cadrele lungi (6–8 s) ale unui film legat: mai multe momente, ca să prindem topirea


def controleaza_cadru(
    salvata: IdeeSalvata, plan: int, video: Path, start: Path | None, final: Path | None, prompt: str, folder: Path,
    extra: str = "",
) -> VerdictPlan:
    """Controlul unui singur cadru al unui film legat, imediat după generare (înainte de cadrul următor,
    care pornește din ultimul lui frame): 5 momente din video, plus imaginea de start și cea de final cerute.
    `extra`: o verificare în plus, cerută de regie pentru acest cadru."""
    from app.services.miscare_video import (
        durata_video,  # import local: evită un ciclu la încărcare
    )

    dir_control = folder / DIR_CONTROL
    dir_control.mkdir(parents=True, exist_ok=True)
    imagini: list[tuple[str, Path]] = []
    for eticheta, cale in (("start (cerut)", start), ("final (cerut)", final)):
        if cale and cale.is_file():
            copie = dir_control / f"plan_{plan:02d}_{eticheta.split()[0]}{cale.suffix}"
            copie.write_bytes(cale.read_bytes())
            imagini.append((eticheta, copie))
    for k, moment in enumerate(momente_control(0.0, durata_video(video), CADRE_CONTROL_LEGAT), start=1):
        imagini.append((f"{k} (video, {moment:.1f} s)", extrage_cadru(video, moment, dir_control / f"plan_{plan:02d}_{k}.jpg")))
    salvata_plan = salvata.model_copy(
        update={"idee": salvata.idee.model_copy(update={"cadre": [c for c in salvata.idee.cadre if c.plan == plan]})}
    )
    prompturi = [prompt if n == plan else "" for n in range(1, len(salvata.idee.planuri) + 1)]
    mesaj = cerere_control(salvata_plan, prompturi, {plan: imagini})
    mesaj += ("\nE un film legat: cadrul pornește exact din ultimul frame al cadrului anterior și trebuie să se termine "
              "pe imaginea „final (cerut)”. Verifică și dacă ploaia, valiza și hainele sunt cum spune descrierea.")
    if extra:
        mesaj += f"\nVERIFICARE CERUTĂ DE REGIZOR (dacă nu trece, pune regenerare: true): {extra}"
    raport = cere_structurat(SISTEM_CONTROL, mesaj, RaportControl, optiuni_control(dir_control))
    verdict = next((v for v in raport.planuri if v.plan == plan), None) or raport.planuri[0]
    (dir_control / f"raport_plan_{plan:02d}.json").write_text(verdict.model_dump_json(indent=2), encoding="utf-8")
    log.info("Control cadrul %d: %s", plan, "REGENERARE" if verdict.regenerare else "ok")
    return verdict
