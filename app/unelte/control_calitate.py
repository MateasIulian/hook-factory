"""Controlul de calitate al unor filme deja generate (fără credite Magnific) și propunerea de regenerare.

Pentru fiecare film: 3 cadre din fiecare plan, verificate de Claude; planurile marcate apar cu costul estimat
al unui video nou. Nu generează nimic.

    python -m app.unelte.control_calitate j_xxxx [j_yyyy ...]
"""

import argparse
import logging
from concurrent.futures import ThreadPoolExecutor

from app.models.control import RaportControl
from app.services import joburi, stocare
from app.services.film import control_film, cost_regenerare


def descrie(job_id: str, raport: RaportControl) -> str:
    salvata = stocare.citeste_idee(joburi.citeste(job_id).idee_id)
    linii = [f"RAPORT {job_id} „{salvata.idee.titlu}”"]
    for v in raport.planuri:
        stare = "REGENERARE" if v.regenerare else "ok"
        linii.append(f"  planul {v.plan}: {stare}{' (defectul e în imaginea de start)' if v.in_imaginea_de_start else ''}")
        linii += [f"    - [{d.tip}, cadrul {d.cadru}, {'vizibil' if d.vizibil else 'minor'}] {d.descriere}" for d in v.defecte]
        if v.regenerare:
            linii.append(f"    prompt corectat: {v.prompt_corectat}")
    marcate = [v.plan for v in raport.planuri if v.regenerare]
    costuri = cost_regenerare(salvata, marcate)
    for n, (model, durata, credite) in costuri.items():
        linii.append(f"  COST planul {n}: {model}, {durata} s, ~{credite} credite")
    linii.append(f"  TOTAL estimat: {sum(c for _, _, c in costuri.values())} credite")
    return "\n".join(linii)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("joburi", nargs="+")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    with ThreadPoolExecutor(max_workers=len(args.joburi)) as executor:
        rapoarte = dict(zip(args.joburi, executor.map(control_film, args.joburi), strict=True))
    for job_id, raport in rapoarte.items():
        print(descrie(job_id, raport))


if __name__ == "__main__":
    main()
