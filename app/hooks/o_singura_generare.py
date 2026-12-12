"""Hook PreToolUse pentru `claude -p`: permite un singur apel al tool-ului de generare pe proces.

Primul apel creează atomic fișierul-marcaj și trece; orice apel următor e refuzat înainte să ruleze,
deci nu consumă credite, orice ar face sesiunea cu instrucțiunile ei.

    python o_singura_generare.py <cale-marcaj>     (apelul tool-ului vine ca JSON pe stdin)
"""

import json
import os
import sys


def decizie(permis: bool, motiv: str) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow" if permis else "deny",
            "permissionDecisionReason": motiv,
        }
    }


def verifica(marcaj: str) -> dict:
    try:
        descriptor = os.open(marcaj, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return decizie(False, "Limită: o singură generare pe apel. Nu reîncerca; raportează rezultatul primei generări.")
    os.close(descriptor)
    return decizie(True, "Prima generare din acest apel.")


def main() -> None:
    sys.stdin.read()  # apelul tool-ului; decizia nu depinde de parametri
    print(json.dumps(verifica(sys.argv[1])))


if __name__ == "__main__":
    main()
