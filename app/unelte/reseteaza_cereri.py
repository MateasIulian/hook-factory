"""Resetează cererile panoului agenției: data/cereri.json devine copia cererilor demo (data/cereri_demo.json).

Datele demo sunt fictive (branduri inventate, emailuri pe domenii .example).

    python -m app.unelte.reseteaza_cereri
"""

import logging

from app.services.talente.stocare_cereri import (
    CALE_CERERI,
    CALE_DEMO,
    reseteaza_din_demo,
)

log = logging.getLogger(__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    numar = reseteaza_din_demo()
    log.info("%s resetat din %s: %d cereri demo", CALE_CERERI.name, CALE_DEMO.name, numar)


if __name__ == "__main__":
    main()
