"""Alinierea timpilor unei idei la beat-urile din fragment."""

from app.models.idei import Cadru, IdeeClaude, TextEcran

GOL_MINIM = 0.4  # secunde: cel mai scurt cadru acceptat după aliniere


def beaturi_relative(beaturi: list[float], start: float, final: float) -> list[float]:
    """Beat-urile din fragment, cu timpi relativi la începutul clipului."""
    return [round(b - start, 3) for b in beaturi if start <= b <= final]


def aliniaza_idee(idee: IdeeClaude, beaturi: list[float], durata: float) -> IdeeClaude:
    return idee.model_copy(
        update={
            "cadre": aliniaza_cadre(idee.cadre, beaturi, durata),
            "text_ecran": aliniaza_texte(idee.text_ecran, beaturi, durata),
        }
    )


def aliniaza_cadre(cadre: list[Cadru], beaturi: list[float], durata: float) -> list[Cadru]:
    """Tăieturile cad pe beat-uri; cadrele acoperă exact 0 → durata, fără goluri."""
    if not cadre:
        return []
    cadre = sorted(cadre, key=lambda c: c.de_la)
    limite = [0.0]
    for cadru in cadre[:-1]:
        taietura = _cel_mai_apropiat(cadru.pana_la, beaturi)
        if taietura - limite[-1] >= GOL_MINIM and durata - taietura >= GOL_MINIM:
            limite.append(taietura)
        else:
            limite.append(limite[-1])  # cadru prea scurt: îl unim cu vecinul
    limite.append(float(durata))

    rezultat: list[Cadru] = []
    for cadru, de_la, pana_la in zip(cadre, limite[:-1], limite[1:], strict=True):
        if pana_la > de_la:
            rezultat.append(Cadru(de_la=de_la, pana_la=pana_la, descriere=cadru.descriere))
    return rezultat


def aliniaza_texte(texte: list[TextEcran], beaturi: list[float], durata: float) -> list[TextEcran]:
    """Textul apare pe beat, își păstrează lungimea, rămâne în clip și nu se suprapune cu următorul."""
    rezultat: list[TextEcran] = []
    for text in sorted(texte, key=lambda t: t.de_la):
        lungime = max(text.pana_la - text.de_la, 1.0)
        de_la = min(max(_cel_mai_apropiat(text.de_la, beaturi), 0.0), durata - 1.0)
        pana_la = min(de_la + lungime, float(durata))
        if rezultat and rezultat[-1].pana_la > de_la:
            rezultat[-1] = rezultat[-1].model_copy(update={"pana_la": round(de_la, 3)})
        rezultat.append(TextEcran(de_la=round(de_la, 3), pana_la=round(pana_la, 3), text=text.text))
    return [t for t in rezultat if t.pana_la > t.de_la]


def _cel_mai_apropiat(timp: float, beaturi: list[float]) -> float:
    if not beaturi:
        return round(timp, 3)
    return min(beaturi, key=lambda b: abs(b - timp))
