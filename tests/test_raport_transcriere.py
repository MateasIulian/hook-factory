from app.models.piesa import Cuvant, Vers
from app.unelte.raport_transcriere import (
    grupuri_repetate,
    portiuni_nesigure,
    sectiuni_refren,
)


def test_portiunile_nesigure_se_grupeaza() -> None:
    cuvinte = [Cuvant(text="sigur", de_la=0, pana_la=0.5, probabilitate=0.95),
               Cuvant(text="ceva", de_la=1.0, pana_la=1.3, probabilitate=0.2),
               Cuvant(text="neclar", de_la=1.5, pana_la=1.9, probabilitate=0.4),
               Cuvant(text="departe", de_la=9.0, pana_la=9.4, probabilitate=0.3)]
    portiuni = portiuni_nesigure(cuvinte)
    assert [(a, b, t) for a, b, t, _ in portiuni] == [(1.0, 1.9, "ceva neclar"), (9.0, 9.4, "departe")]


def test_refrenul_si_hookul_din_versurile_repetate() -> None:
    v = lambda a, t: Vers(de_la=a, pana_la=a + 3, text=t)  # noqa: E731
    versuri = [v(10, "Strofa unu"), v(30, "Să danseze fetele!"), v(34, "Toată noaptea"), v(38, "să danseze fetele"),
               v(70, "Strofa doi"), v(90, "Să danseze fetele"), v(94, "toată noaptea"), v(98, "Să danseze fetele")]
    grupuri = grupuri_repetate(versuri)
    assert len(grupuri[0]) == 4 and grupuri[0][0].text == "Să danseze fetele!"  # hook-ul: cel mai repetat
    assert sectiuni_refren(grupuri) == [(30, 41), (90, 101)]
