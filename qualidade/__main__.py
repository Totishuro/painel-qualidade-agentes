"""python -m qualidade importar | checar | painel | demo"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from . import banco, metricas, painel

EXEMPLOS = Path(__file__).parent.parent / "exemplos"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m qualidade")
    p.add_argument("--banco", default="qualidade.db")
    sub = p.add_subparsers(dest="comando", required=True)

    i = sub.add_parser("importar", help="grava uma rodada no histórico")
    i.add_argument("arquivo", type=Path)
    i.add_argument("--formato", choices=["jsonl", "agente-sql"], default="jsonl")
    i.add_argument("--versao", help="obrigatório no formato agente-sql")
    i.add_argument("--modelo")
    i.add_argument("--data", help="AAAA-MM-DD HH:MM (padrão: data do arquivo)")
    i.add_argument("--usd-por-milhao", type=float, help="preço médio por milhão de tokens, para estimar custo")

    c = sub.add_parser("checar", help="sai com erro se a última rodada regrediu (para usar no CI)")
    c.add_argument("agente")
    c.add_argument("--queda-acerto", type=float, default=5.0, help="pontos percentuais tolerados")
    c.add_argument("--alta-custo", type=float, default=20.0, help="%% de alta de custo tolerada")
    c.add_argument("--alta-tempo", type=float, default=30.0, help="%% de alta no p95 tolerada")

    g = sub.add_parser("painel", help="gera o HTML")
    g.add_argument("--saida", default="saida/painel.html")
    d = sub.add_parser("demo", help="monta um banco temporário com os exemplos e gera o painel")
    d.add_argument("--saida", default="saida/painel.html")
    a = p.parse_args(argv)

    if a.comando == "demo":
        caminho = Path(tempfile.mkdtemp()) / "demo.db"
        con = banco.abrir(caminho)
        banco.importar_jsonl(con, EXEMPLOS / "historico.jsonl")
        banco.importar_agente_sql(con, EXEMPLOS / "agente-sql-resultado.json", "v7", "modelo-medio",
                                  "2026-12-15 21:10", usd_por_milhao_tokens=4.0)
        print(f"Painel em {painel.gerar(metricas.rodadas(con), Path(a.saida))}")
        return 0

    con = banco.abrir(a.banco)
    if a.comando == "importar":
        if a.formato == "agente-sql":
            if not a.versao:
                p.error("--versao é obrigatório no formato agente-sql")
            banco.importar_agente_sql(con, a.arquivo, a.versao, a.modelo, a.data, a.usd_por_milhao)
        else:
            banco.importar_jsonl(con, a.arquivo)
        print("importado")
    elif a.comando == "checar":
        hist = metricas.rodadas(con, a.agente)
        if len(hist) < 2:
            print("Precisa de pelo menos duas rodadas para comparar.")
            return 0
        problemas = metricas.comparar(hist[-2], hist[-1], metricas.Limites(a.queda_acerto, a.alta_custo, a.alta_tempo))
        for prob in problemas:
            print(f"REGRESSÃO: {prob}")
        if not problemas:
            print(f"{a.agente} {hist[-1].versao}: sem regressão contra {hist[-2].versao}.")
        return 1 if problemas else 0
    elif a.comando == "painel":
        print(f"Painel em {painel.gerar(metricas.rodadas(con), Path(a.saida))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
