"""Controlul de calitate al planurilor video: ce întoarce Claude după ce vede cadrele."""

from typing import Literal

from app.models.baza import SchemaStricta

TipDefect = Literal["maini_degete", "fata", "corp", "obiect_aparut_disparut", "dublura", "continuitate", "alt"]


class Defect(SchemaStricta):
    tip: TipDefect
    cadru: str  # „start” (imaginea din storyboard) sau 1, 2, 3 (cadrele din video)
    descriere: str  # concret, în română
    vizibil: bool  # se vede la o vizionare normală, pe telefon


class VerdictPlan(SchemaStricta):
    plan: int
    defecte: list[Defect]
    in_imaginea_de_start: bool  # defectul e deja în imaginea din storyboard: un video nou n-ar repara
    regenerare: bool
    prompt_corectat: str  # promptul video nou, în engleză ("" dacă planul nu se regenerează)


class RaportControl(SchemaStricta):
    planuri: list[VerdictPlan]


class AlegereVarianta(SchemaStricta):
    plan: int
    varianta: int  # de la 1
    motiv: str  # pe scurt, în română
    defecte_ramase: str  # ce defecte are varianta aleasă ("" dacă e curată)


class AlegeriVariante(SchemaStricta):
    alegeri: list[AlegereVarianta]
