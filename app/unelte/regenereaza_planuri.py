"""Regenerează anumite planuri dintr-un storyboard existent (ex. cele în care personajul pozează).

Planurile noi folosesc prompturile actuale și același personaj (referința ideii; la clipul erou, fotografia
și foaia lui, cu variante alese de controlul de calitate). Imaginile vechi rămân în `vechi/`;
clipul de previzualizare și costul jobului se actualizează.

    python -m app.unelte.regenereaza_planuri j_xxxx:1,2,3 j_yyyy:4 [...]
"""

import argparse
import logging
from concurrent.futures import ThreadPoolExecutor

from app.services.generare import regenereaza_planuri_storyboard

log = logging.getLogger(__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cereri", nargs="+", help="job:plan,plan (ex. j_1234:1,3)")
    args = parser.parse_args()
    cereri = {c.split(":")[0]: [int(n) for n in c.split(":")[1].split(",")] for c in args.cereri}
    with ThreadPoolExecutor(max_workers=len(cereri)) as executor:
        rezultate = {j: executor.submit(regenereaza_planuri_storyboard, j, numere) for j, numere in cereri.items()}
    for j, viitor in rezultate.items():
        try:
            cost, clip = viitor.result()
            print(f"{j}: planurile {cereri[j]} refăcute, {cost} credite, clip: {clip}")
        except Exception as exc:
            print(f"{j}: EROARE {exc}")


if __name__ == "__main__":
    main()
