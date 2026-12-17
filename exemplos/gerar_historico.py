"""Gera exemplos/historico.jsonl e exemplos/agente-sql-resultado.json.

Histórico INVENTADO para demonstrar o painel: as rodadas, acertos, tokens, tempos e
custos não vêm de execuções reais. Os nomes dos casos são os mesmos dos projetos
agente-sql-vendas e pedido-email-n8n.
"""

import json
import random
from pathlib import Path

PASTA = Path(__file__).parent
SQL = ["receita_2025", "pior_transportadora", "clientes_classe_a", "regiao_maior_receita", "pedidos_abertos",
       "ticket_canal", "otif_2026", "familia_sudeste", "cancelados_2026", "carteira_atrasada", "fora_escopo_margem"]
PEDIDO = ["oc_77812", "material_manutencao", "pedido_graxa", "oc_77830", "pedido_urgente", "orcamento_pedido", "boleto"]

# (versão, data, modelo, casos que falham, tokens médios, segundos médios, US$ por milhão de tokens)
RODADAS_SQL = [
    ("v1", "2026-11-03 21:10", "modelo-medio", {"pior_transportadora", "otif_2026", "carteira_atrasada", "ticket_canal", "fora_escopo_margem"}, 5200, 9.5, 4.0),
    ("v2", "2026-11-10 20:40", "modelo-medio", {"otif_2026", "carteira_atrasada", "fora_escopo_margem"}, 5600, 9.8, 4.0),
    ("v3", "2026-11-17 22:05", "modelo-medio", {"carteira_atrasada"}, 6100, 10.4, 4.0),
    ("v4", "2026-11-24 21:30", "modelo-grande", set(), 6300, 13.9, 9.0),
    ("v5", "2026-12-01 20:15", "modelo-medio", {"otif_2026", "cancelados_2026"}, 4800, 8.7, 4.0),
    ("v6", "2026-12-08 21:00", "modelo-medio", {"carteira_atrasada"}, 5000, 8.9, 4.0),
]
RODADAS_PEDIDO = [
    ("v1", "2026-11-05 22:00", "qwen2.5:7b (local)", {"material_manutencao", "orcamento_pedido", "pedido_urgente"}, 1900, 14.0),
    ("v2", "2026-11-19 21:20", "qwen2.5:7b (local)", {"orcamento_pedido"}, 2100, 15.2),
    ("v3", "2026-12-03 21:45", "qwen2.5:7b (local)", {"orcamento_pedido", "boleto"}, 2050, 14.8),
    ("v4", "2026-12-10 20:50", "qwen2.5:7b (local)", {"orcamento_pedido"}, 2000, 13.1),
]


def main():
    rnd = random.Random(7)
    linhas = []
    for versao, data, modelo, falham, tokens, seg, preco in RODADAS_SQL:
        for caso in SQL:
            t = int(tokens * rnd.uniform(0.6, 1.5))
            linhas.append({"agente": "agente-sql-vendas", "versao": versao, "modelo": modelo, "data": data, "caso": caso,
                           "passou": caso not in falham, "tokens": t, "segundos": round(seg * rnd.uniform(0.5, 1.8), 2),
                           "custo_usd": round(t * preco / 1e6, 6)})
    for versao, data, modelo, falham, tokens, seg in RODADAS_PEDIDO:
        for caso in PEDIDO:
            linhas.append({"agente": "pedido-email-n8n", "versao": versao, "modelo": modelo, "data": data, "caso": caso,
                           "passou": caso not in falham, "tokens": int(tokens * rnd.uniform(0.7, 1.3)),
                           "segundos": round(seg * rnd.uniform(0.6, 1.6), 2), "custo_usd": 0.0})
    (PASTA / "historico.jsonl").write_text("\n".join(json.dumps(l, ensure_ascii=False) for l in linhas) + "\n", encoding="utf-8")

    # Uma rodada nova no formato que o agente-sql-vendas grava (evals/resultado.json)
    falham = {"otif_2026"}
    casos = [{"id": c, "pergunta": "...", "passou": c not in falham, "resposta": "...", "sql_agente": "...", "passos": 2,
              "tokens": int(5100 * rnd.uniform(0.6, 1.5)), "segundos": round(9 * rnd.uniform(0.5, 1.8), 2)} for c in SQL]
    resultado = {"acertos": sum(c["passou"] for c in casos), "total": len(casos), "taxa_acerto": 0.0,
                 "tokens_total": sum(c["tokens"] for c in casos), "casos": casos}
    resultado["taxa_acerto"] = round(100 * resultado["acertos"] / resultado["total"], 1)
    (PASTA / "agente-sql-resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(len(linhas), "linhas no histórico")


if __name__ == "__main__":
    main()
