"""Reface montajul unor filme deja generate, după regulile actuale de tăiere (fără credite).

    python -m app.unelte.remonteaza j_xxxx [j_yyyy ...]
"""

import argparse
import logging

from app.services import joburi, stocare
from app.services.clip import miscari_surse, momente_in_plan
from app.services.film import remonteaza, surse_film


def descrie(job_id: str) -> str:
    """Tăieturile și textele clipului refăcut, ca să se poată verifica dintr-o privire."""
    salvata = stocare.citeste_idee(joburi.citeste(job_id).idee_id)
    idee = salvata.idee
    surse = surse_film(joburi.dir_job(job_id), len(idee.planuri))
    momente = momente_in_plan(idee.cadre, miscari_surse(surse))
    linii = [f"{job_id} „{idee.titlu}” ({salvata.format}, {salvata.durata} s)"]
    for cadru, moment in zip(idee.cadre, momente, strict=True):
        linii.append(
            f"  {cadru.de_la:6.2f}–{cadru.pana_la:6.2f} s ({cadru.pana_la - cadru.de_la:.2f} s)  planul {cadru.plan}, "
            f"din video {moment:.1f}–{moment + cadru.pana_la - cadru.de_la:.1f} s  | {cadru.vers}"
        )
    linii += [f"  text {t.de_la:6.2f}–{t.pana_la:6.2f} s  {t.text}" for t in idee.text_ecran]
    return "\n".join(linii)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("joburi", nargs="+")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for job_id in args.joburi:
        clip = remonteaza(job_id)
        print(f"CLIP {clip}\n{descrie(job_id)}")


if __name__ == "__main__":
    main()
