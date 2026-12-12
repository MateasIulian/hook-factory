"""Importă piesele puse de mână în piese/ (`<nume>.mp3` + `<nume>.txt` cu versurile).

- Dacă `<nume>.txt` lipsește sau e gol, Whisper transcrie piesa și scrie versurile în el, ca să poată fi corectate.
- Piesa se înregistrează o singură dată (piese/index.json: nume → piesa_id).
- La o rulare nouă, versurile din `<nume>.txt` (eventual corectate) înlocuiesc versurile piesei înregistrate.

    python -m app.unelte.importa_piese [--sari bambolina] [--doar-transcriere]
"""

import argparse
import json
import logging
from pathlib import Path

from app.config import setari
from app.services import stocare
from app.services.piese import adauga_piesa
from app.services.transcriere import transcrie

log = logging.getLogger(__name__)

INDEX = "index.json"


def fisiere_mp3(sari: list[str]) -> list[Path]:
    return [f for f in sorted(setari().dir_piese.glob("*.mp3")) if not any(s in f.stem for s in sari)]


def asigura_versuri(mp3: Path) -> str:
    """Versurile din `<nume>.txt`; dacă lipsesc, le transcrie și le scrie acolo."""
    txt = mp3.with_suffix(".txt")
    versuri = txt.read_text("utf-8").strip() if txt.is_file() else ""
    if not versuri:
        versuri = transcrie(mp3)
        txt.write_text(versuri + "\n", encoding="utf-8")
        log.info("Versuri transcrise în %s", txt.name)
    return versuri


def citeste_index() -> dict[str, str]:
    cale = setari().dir_piese / INDEX
    return json.loads(cale.read_text("utf-8")) if cale.is_file() else {}


def inregistreaza(mp3: Path, versuri: str, index: dict[str, str]) -> str:
    """Piesa înregistrată pentru `mp3`: nouă, sau existentă cu versurile actualizate."""
    if (piesa_id := index.get(mp3.stem)) and stocare.dir_piesa(piesa_id).is_dir():
        stocare.salveaza_versuri(piesa_id, versuri)
        return piesa_id
    piesa_id, _ = adauga_piesa(mp3.read_bytes(), versuri, titlu=mp3.stem)
    index[mp3.stem] = piesa_id
    (setari().dir_piese / INDEX).write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    return piesa_id


def importa(sari: list[str], doar_transcriere: bool = False) -> dict[str, str]:
    index = citeste_index()
    rezultat = {}
    for mp3 in fisiere_mp3(sari):
        versuri = asigura_versuri(mp3)
        if not doar_transcriere:
            rezultat[mp3.stem] = inregistreaza(mp3, versuri, index)
    return rezultat


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sari", nargs="*", default=[], help="părți din nume de sărit (ex. bambolina)")
    parser.add_argument("--doar-transcriere", action="store_true", help="doar completează .txt-urile goale")
    args = parser.parse_args()
    for nume, piesa_id in importa(args.sari, args.doar_transcriere).items():
        print(f"{piesa_id}  {nume}")


if __name__ == "__main__":
    main()
