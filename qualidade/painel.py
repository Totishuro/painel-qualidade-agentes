"""Painel HTML: evolução de acerto, custo e tempo por agente, alertas e casos instáveis."""

from __future__ import annotations

import html
from pathlib import Path

from .metricas import Rodada, comparar, instaveis


def linha_svg(valores: list[float | None], rotulos: list[str], cor: str, formato: str, largura=360, altura=120) -> str:
    pontos = [(i, v) for i, v in enumerate(valores) if v is not None]
    if not pontos:
        return "<p class='nota'>Sem dado.</p>"
    menor, maior = min(v for _, v in pontos), max(v for _, v in pontos)
    faixa = (maior - menor) or 1
    n = max(len(valores) - 1, 1)

    def xy(i, v):
        return 20 + i * (largura - 40) / n, 12 + (maior - v) * (altura - 36) / faixa

    caminho = " ".join(f"{x:.1f},{y:.1f}" for x, y in (xy(i, v) for i, v in pontos))
    marcas = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{cor}"><title>{html.escape(rotulos[i])}: {formato.format(v)}</title></circle>'
        f'<text x="{x:.1f}" y="{altura - 4}" font-size="10" text-anchor="middle">{html.escape(rotulos[i])}</text>'
        for i, v in pontos for x, y in [xy(i, v)]
    )
    return (f'<svg viewBox="0 0 {largura} {altura}" width="100%"><polyline fill="none" stroke="{cor}" stroke-width="2" '
            f'points="{caminho}"/>{marcas}</svg>')


def _fmt_usd(v):
    return "–" if v is None else f"US$ {v:.4f}"


def secao_agente(agente: str, historico: list[Rodada]) -> str:
    ultima = historico[-1]
    baixo, alto = ultima.intervalo
    problemas = comparar(historico[-2], ultima) if len(historico) > 1 else []
    alerta = ("<div class='alerta'><strong>Regressão na última rodada</strong><ul>"
              + "".join(f"<li>{html.escape(p)}</li>" for p in problemas) + "</ul></div>") if problemas else \
             "<div class='ok'>Última rodada sem regressão contra a anterior.</div>"
    instavel = instaveis(historico)
    rot = [r.versao for r in historico]
    tabela = "".join(
        f"<tr><td>{html.escape(r.versao)}</td><td>{r.data}</td><td>{html.escape(r.modelo or '')}</td>"
        f"<td>{r.acertos}/{r.total} ({100 * r.taxa:.0f}%)</td><td>{100 * r.intervalo[0]:.0f}–{100 * r.intervalo[1]:.0f}%</td>"
        f"<td>{_fmt_usd(r.custo_total)}</td><td>{_fmt_usd(r.custo_por_acerto)}</td>"
        f"<td>{'' if r.p95_segundos is None else f'{r.p95_segundos:.1f}s'}</td></tr>"
        for r in reversed(historico)
    )
    return f"""
<section><h2>{html.escape(agente)}</h2>
<p class="destaque">Versão {html.escape(ultima.versao)}: <strong>{100 * ultima.taxa:.0f}% de acerto</strong>
({ultima.acertos} de {ultima.total}; intervalo de 95%: {100 * baixo:.0f}% a {100 * alto:.0f}%)</p>
{alerta}
<div class="grade">
 <div><h3>Acerto (%)</h3>{linha_svg([100 * r.taxa for r in historico], rot, "#1a7f37", "{:.0f}%")}</div>
 <div><h3>Custo por acerto</h3>{linha_svg([r.custo_por_acerto for r in historico], rot, "#bf3989", "US$ {:.4f}")}</div>
 <div><h3>Tempo p95 por caso</h3>{linha_svg([r.p95_segundos for r in historico], rot, "#1f6feb", "{:.1f}s")}</div>
</div>
{"<p><strong>Casos instáveis</strong> (trocam entre passar e falhar): " + ", ".join(f"{html.escape(c)} ({n}x)" for c, n in instavel.items()) + "</p>" if instavel else ""}
<table><tr><th>Versão</th><th>Data</th><th>Modelo</th><th>Acerto</th><th>Intervalo 95%</th><th>Custo da rodada</th><th>Custo por acerto</th><th>p95</th></tr>{tabela}</table>
</section>"""


def gerar(todas: list[Rodada], destino: Path) -> Path:
    por_agente: dict[str, list[Rodada]] = {}
    for r in todas:
        por_agente.setdefault(r.agente, []).append(r)
    corpo = "".join(secao_agente(a, h) for a, h in por_agente.items())
    pagina = f"""<!doctype html><html lang="pt-br"><head><meta charset="utf-8"><title>Qualidade dos agentes</title>
<style>body{{font-family:system-ui,sans-serif;max-width:1150px;margin:2rem auto;color:#222}}
.grade{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:1rem}}
section{{border-top:2px solid #eee;margin-top:2rem;padding-top:1rem}}h3{{font-size:.95rem;margin:.5rem 0}}
.alerta{{background:#fff1f0;border-left:4px solid #b42318;padding:.5rem 1rem}}.ok{{background:#effaf3;border-left:4px solid #1a7f37;padding:.5rem 1rem}}
table{{border-collapse:collapse;width:100%;margin-top:1rem;font-size:.9rem}}td,th{{border-bottom:1px solid #eee;padding:.3rem;text-align:left}}
.destaque{{font-size:1.1rem}}.nota{{color:#666}}</style></head><body>
<h1>Qualidade dos agentes</h1>
<p class="nota">Cada rodada é o conjunto de casos de avaliação do agente rodado numa versão. A regressão compara com a rodada anterior do mesmo agente.</p>
{corpo}</body></html>"""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(pagina, encoding="utf-8")
    return destino
