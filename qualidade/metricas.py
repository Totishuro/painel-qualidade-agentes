"""Métricas por rodada e checagem de regressão contra a rodada anterior."""

from __future__ import annotations

import math
from dataclasses import dataclass, field


def wilson(acertos: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de 95% para a taxa de acerto. Com 11 perguntas, 82% pode ser qualquer coisa entre ~52% e ~95%."""
    if total == 0:
        return 0.0, 0.0
    p = acertos / total
    centro = (p + z * z / (2 * total)) / (1 + z * z / total)
    margem = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return max(0.0, centro - margem), min(1.0, centro + margem)


def percentil(valores: list[float], p: float) -> float | None:
    v = sorted(x for x in valores if x is not None)
    if not v:
        return None
    k = (len(v) - 1) * p
    baixo, alto = math.floor(k), math.ceil(k)
    return v[baixo] + (v[alto] - v[baixo]) * (k - baixo)


@dataclass
class Rodada:
    id: int
    agente: str
    versao: str
    modelo: str | None
    data: str
    total: int
    acertos: int
    tokens_medio: float | None
    p50_segundos: float | None
    p95_segundos: float | None
    custo_total: float | None
    passou: dict[str, bool] = field(repr=False, default_factory=dict)

    @property
    def taxa(self) -> float:
        return self.acertos / self.total if self.total else 0.0

    @property
    def intervalo(self) -> tuple[float, float]:
        return wilson(self.acertos, self.total)

    @property
    def custo_por_acerto(self) -> float | None:
        return self.custo_total / self.acertos if self.custo_total is not None and self.acertos else None


def rodadas(con, agente: str | None = None) -> list[Rodada]:
    filtro, args = ("where agente = ?", (agente,)) if agente else ("", ())
    saida = []
    for r in con.execute(f"select * from rodadas {filtro} order by agente, data", args).fetchall():
        casos = con.execute("select * from casos where rodada_id = ?", (r["id"],)).fetchall()
        tokens = [c["tokens"] for c in casos if c["tokens"] is not None]
        segundos = [c["segundos"] for c in casos]
        custos = [c["custo_usd"] for c in casos]
        saida.append(Rodada(
            r["id"], r["agente"], r["versao"], r["modelo"], r["data"], len(casos), sum(c["passou"] for c in casos),
            sum(tokens) / len(tokens) if tokens else None, percentil(segundos, 0.5), percentil(segundos, 0.95),
            sum(custos) if custos and all(c is not None for c in custos) else None,
            {c["caso"]: bool(c["passou"]) for c in casos},
        ))
    return saida


@dataclass
class Limites:
    queda_acerto_pp: float = 5.0     # pontos percentuais
    alta_custo_pct: float = 20.0
    alta_p95_pct: float = 30.0


def comparar(anterior: Rodada, atual: Rodada, limites: Limites = Limites()) -> list[str]:
    """Lista de problemas da rodada atual contra a anterior. Lista vazia = pode seguir."""
    problemas = []
    quebrados = sorted(c for c, ok in anterior.passou.items() if ok and atual.passou.get(c) is False)
    if quebrados:
        problemas.append(f"{len(quebrados)} caso(s) que passavam agora falham: {', '.join(quebrados)}")
    queda = 100 * (anterior.taxa - atual.taxa)
    if queda > limites.queda_acerto_pp:
        problemas.append(f"acerto caiu {queda:.1f} pontos ({100 * anterior.taxa:.0f}% -> {100 * atual.taxa:.0f}%)")
    if anterior.custo_total and atual.custo_total:
        alta = 100 * (atual.custo_total / anterior.custo_total - 1)
        if alta > limites.alta_custo_pct:
            problemas.append(f"custo subiu {alta:.0f}% (US$ {anterior.custo_total:.4f} -> US$ {atual.custo_total:.4f})")
    if anterior.p95_segundos and atual.p95_segundos:
        alta = 100 * (atual.p95_segundos / anterior.p95_segundos - 1)
        if alta > limites.alta_p95_pct:
            problemas.append(f"tempo p95 subiu {alta:.0f}% ({anterior.p95_segundos:.1f}s -> {atual.p95_segundos:.1f}s)")
    return problemas


def instaveis(historico: list[Rodada], minimo_trocas: int = 2) -> dict[str, int]:
    """Casos que ficam trocando entre passar e falhar: sinal de pergunta ambígua ou agente sem determinismo."""
    trocas: dict[str, int] = {}
    for a, b in zip(historico, historico[1:]):
        for caso, ok in b.passou.items():
            if caso in a.passou and a.passou[caso] != ok:
                trocas[caso] = trocas.get(caso, 0) + 1
    return {c: n for c, n in sorted(trocas.items(), key=lambda x: -x[1]) if n >= minimo_trocas}
