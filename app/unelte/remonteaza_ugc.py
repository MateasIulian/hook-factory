"""Remontează un clip ugc din video-ul lui (filmare continuă), după regulile actuale ale rețetei, fără credite:
hook-ul până la titlu, titlul „Artist – Titlu” în ultimele 2 s, textul mutat de pe fețe de controlul de calitate,
zoom digital opțional (crop lipit sus).

    python -m app.unelte.remonteaza_ugc <idee_id> <video> <iesire.mp4> [--zoom 1.3] [--preferata 0.68]
"""

import argparse
import logging
from pathlib import Path

from app.services import stocare
from app.services.clip import monteaza_idee, pozitii_text_automat
from app.services.idei import reaplica_reguli


def remonteaza(idee_id: str, video: Path, iesire: Path, zoom: float = 1.0, preferata: float | None = None) -> Path:
    salvata = reaplica_reguli(stocare.citeste_idee(idee_id))
    salvata = salvata.model_copy(update={"regie": salvata.regie.model_copy(update={"zoom": zoom, "pozitii_text": {}})})
    pozitii = pozitii_text_automat(salvata, [video], iesire.parent, preferata)
    salvata = salvata.model_copy(update={"regie": salvata.regie.model_copy(update={"pozitii_text": pozitii})})
    stocare.salveaza_idee(salvata)
    logging.info("Texte: %s", [(t.de_la, t.pana_la, t.text, pozitii.get(j)) for j, t in enumerate(salvata.idee.text_ecran)])
    return monteaza_idee(salvata, [video], iesire)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("idee_id")
    parser.add_argument("video", type=Path)
    parser.add_argument("iesire", type=Path)
    parser.add_argument("--zoom", type=float, default=1.0)
    parser.add_argument("--preferata", type=float, default=None, help="poziția dorită a textului (fracție din înălțime)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    print("CLIP", remonteaza(args.idee_id, args.video, args.iesire, args.zoom, args.preferata))


if __name__ == "__main__":
    main()
