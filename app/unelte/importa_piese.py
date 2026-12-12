"""Importă piesele puse de mână în piese/ (`<nume>.mp3` + `<nume>.txt` cu versurile).

- Dacă `<nume>.txt` lipsește sau e gol (sau cu --retranscrie), Whisper transcrie piesa: versurile în `<nume>.txt`,
  ca să poată fi corectate, timpii lor în `<nume>.timp.json` și fiecare cuvânt, cu timpii și încrederea lui,
  în `<nume>.cuvinte.json` (copiat și lângă piesă, în `cuvinte_timp.json`).
- Piesa se înregistrează o singură dată (piese/index.json: nume → piesa_id).
- La o rulare nouă, versurile din `<nume>.txt` (eventual corectate) înlocuiesc versurile piesei înregistrate.
- Opțional, `<nume>.fragment.txt` conține secunda de start a fragmentului ales de om; `/idei` îl folosește
  atunci în locul alegerii automate. Fără fișier, alegerea rămâne automată.
- Opțional, `<nume>.titlu.txt` conține titlul piesei (apare la finalul teaserului); fără el, titlul e numele fișierului.

    python -m app.unelte.importa_piese [--doar no-hate] [--sari bambolina] [--doar-transcriere] [--retranscrie]
"""

import argparse
import json
import logging
from pathlib import Path

from app.config import setari
from app.models.piesa import Cuvant, Vers
from app.services import brand_safety, stocare
from app.services.piese import adauga_piesa
from app.services.transcriere import text_versuri, transcrie_cu_cuvinte

log = logging.getLogger(__name__)

INDEX = "index.json"


def fisiere_mp3(sari: list[str], doar: list[str] | None = None) -> list[Path]:
    return [
        f for f in sorted(setari().dir_piese.glob("*.mp3"))
        if not any(s in f.stem for s in sari) and (not doar or any(d in f.stem for d in doar))
    ]


def asigura_versuri(mp3: Path, retranscrie: bool = False) -> tuple[str, list[Vers]]:
    """Versurile din `<nume>.txt` și timpii din `<nume>.timp.json`; transcrie dacă lipsesc sau la cerere."""
    txt, timp = mp3.with_suffix(".txt"), mp3.with_suffix(".timp.json")
    versuri = txt.read_text("utf-8").strip() if txt.is_file() else ""
    if retranscrie or not versuri:
        transcrise, cuvinte = transcrie_cu_cuvinte(mp3)
        txt.write_text(text_versuri(transcrise) + "\n", encoding="utf-8")
        mp3.with_suffix(".cuvinte.json").write_text(
            json.dumps([c.model_dump() for c in cuvinte], ensure_ascii=False, indent=1), encoding="utf-8"
        )
        timp.write_text(json.dumps([v.model_dump() for v in transcrise], ensure_ascii=False, indent=1), encoding="utf-8")
        log.info("Versuri transcrise în %s (+ timpii în %s)", txt.name, timp.name)
        return text_versuri(transcrise), transcrise
    timpi = [Vers.model_validate(v) for v in json.loads(timp.read_text("utf-8"))] if timp.is_file() else []
    return versuri, timpi


def citeste_index() -> dict[str, str]:
    cale = setari().dir_piese / INDEX
    return json.loads(cale.read_text("utf-8")) if cale.is_file() else {}


def inregistreaza(mp3: Path, versuri: str, timpi: list[Vers], index: dict[str, str]) -> str:
    """Piesa înregistrată pentru `mp3`: nouă, sau existentă cu versurile (și timpii) actualizați."""
    piesa_id = index.get(mp3.stem)
    if not (piesa_id and stocare.dir_piesa(piesa_id).is_dir()):
        piesa_id, _ = adauga_piesa(mp3.read_bytes(), versuri, titlu=titlu(mp3))
        index[mp3.stem] = piesa_id
        (setari().dir_piese / INDEX).write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    stocare.salveaza_versuri(piesa_id, versuri)
    if timpi:
        stocare.salveaza_versuri_timp(piesa_id, timpi)
    if (cuvinte := mp3.with_suffix(".cuvinte.json")).is_file():
        stocare.salveaza_cuvinte_timp(piesa_id, [Cuvant.model_validate(c) for c in json.loads(cuvinte.read_text("utf-8"))])
    stocare.salveaza_start_ales(piesa_id, start_ales(mp3))
    try:  # raportul de brand safety al versurilor: doar avertizează, nu oprește importul
        raport = brand_safety.analizeaza(piesa_id)
        log.info("%s: brand safety %s (%s)", mp3.stem, raport.nivel_general, raport.rezumat)
    except Exception:
        log.exception("%s: raportul de brand safety a eșuat", mp3.stem)
    stocare.salveaza_titlu(piesa_id, titlu(mp3))
    return piesa_id


def titlu(mp3: Path) -> str:
    fisier = mp3.with_suffix(".titlu.txt")
    return (fisier.read_text("utf-8").strip() if fisier.is_file() else "") or mp3.stem


def start_ales(mp3: Path) -> float | None:
    fisier = mp3.with_suffix(".fragment.txt")
    return float(fisier.read_text("utf-8").strip().replace(",", ".")) if fisier.is_file() else None


def importa(sari: list[str], doar_transcriere: bool = False, retranscrie: bool = False,
            doar: list[str] | None = None) -> dict[str, str]:
    index = citeste_index()
    rezultat = {}
    for mp3 in fisiere_mp3(sari, doar):
        versuri, timpi = asigura_versuri(mp3, retranscrie)
        if not doar_transcriere:
            rezultat[mp3.stem] = inregistreaza(mp3, versuri, timpi, index)
    return rezultat


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sari", nargs="*", default=[], help="părți din nume de sărit (ex. bambolina)")
    parser.add_argument("--doar", nargs="*", default=[], help="doar piesele care conțin în nume (ex. no-hate)")
    parser.add_argument("--doar-transcriere", action="store_true", help="doar completează .txt-urile goale")
    parser.add_argument("--retranscrie", action="store_true", help="transcrie din nou (suprascrie .txt și timpii)")
    args = parser.parse_args()
    for nume, piesa_id in importa(args.sari, args.doar_transcriere, args.retranscrie, args.doar).items():
        print(f"{piesa_id}  {nume}")


if __name__ == "__main__":
    main()
