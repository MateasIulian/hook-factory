"""Regenerează anumite planuri dintr-un storyboard existent (ex. cele în care personajul pozează).

Planurile noi folosesc prompturile actuale și același personaj (referința ideii). Imaginile vechi
se înlocuiesc doar după ce cele noi au reușit; clipul de previzualizare și costul jobului se actualizează.

    python -m app.unelte.regenereaza_planuri j_xxxx:1,2,3 j_yyyy:4 [...]
"""

import argparse
import logging
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from app.config import setari
from app.services import joburi, magnific, stocare
from app.services.clip import monteaza_idee
from app.services.film import recupereaza_ids_planuri
from app.services.generare import ruleaza_in_paralel
from app.services.prompturi_imagini import prompt_plan

log = logging.getLogger(__name__)


def regenereaza(job_id: str, numere: list[int]) -> tuple[int, Path]:
    """Întoarce (creditele noi, clipul refăcut)."""
    job = joburi.citeste(job_id)
    salvata = stocare.citeste_idee(job.idee_id)
    personaj = stocare.citeste_personaj(salvata.piesa_id, salvata.idee.idee_id)
    if personaj is None:
        raise RuntimeError(f"{job_id}: ideea nu are personaj salvat.")
    ids_planuri = recupereaza_ids_planuri(job)
    folder = joburi.dir_job(job_id)

    noi: list[str] = []
    planuri = salvata.idee.planuri
    sarcini = {
        n: partial(magnific.genereaza_imagine, prompt_plan(salvata, planuri[n - 1]), folder / f"nou_plan_{n:02d}", personaj[0])
        for n in numere
    }
    imagini_noi = ruleaza_in_paralel(
        sarcini, setari().imagini_in_paralel, lambda p, e: log.info("%s: %s", job_id, e), "regenerez", noi, ids_planuri
    )
    for n, nou in imagini_noi.items():  # înlocuim abia acum, după ce toate au reușit
        for vechi in folder.glob(f"plan_{n:02d}.*"):
            vechi.unlink()
        nou.rename(folder / f"plan_{n:02d}{nou.suffix}")

    imagini = [next(folder.glob(f"plan_{n:02d}.*")) for n in range(1, len(planuri) + 1)]
    clip = monteaza_idee(salvata, imagini, folder / "clip.mp4")
    cost = magnific.cost_real(noi)
    joburi.actualizeaza(
        job_id,
        identificatori=[*job.identificatori, *noi],
        planuri_ids=ids_planuri,
        imagini=[joburi.url_output(job_id, i) for i in imagini],
        cost_credite=(job.cost_credite or 0) + cost,
    )
    return cost, clip


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cereri", nargs="+", help="job:plan,plan (ex. j_1234:1,3)")
    args = parser.parse_args()
    cereri = {c.split(":")[0]: [int(n) for n in c.split(":")[1].split(",")] for c in args.cereri}
    with ThreadPoolExecutor(max_workers=len(cereri)) as executor:
        rezultate = {j: executor.submit(regenereaza, j, numere) for j, numere in cereri.items()}
    for j, viitor in rezultate.items():
        try:
            cost, clip = viitor.result()
            print(f"{j}: planurile {cereri[j]} refăcute, {cost} credite, clip: {clip}")
        except Exception as exc:
            print(f"{j}: EROARE {exc}")


if __name__ == "__main__":
    main()
