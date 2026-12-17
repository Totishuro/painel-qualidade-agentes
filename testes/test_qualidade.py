import json
from pathlib import Path

import pytest

from qualidade import banco, metricas, painel
from qualidade.__main__ import main

EX = Path(__file__).parent.parent / "exemplos"


def caso(agente, versao, data, nome, passou, tokens=1000, segundos=5.0, custo=0.004):
    return {"agente": agente, "versao": versao, "modelo": "m", "data": data, "caso": nome, "passou": passou,
            "tokens": tokens, "segundos": segundos, "custo_usd": custo}


def jsonl(tmp_path, linhas):
    arq = tmp_path / "h.jsonl"
    arq.write_text("\n".join(json.dumps(l) for l in linhas), encoding="utf-8")
    return arq


@pytest.fixture
def con(tmp_path):
    return banco.abrir(tmp_path / "t.db")


def test_wilson_e_percentil():
    baixo, alto = metricas.wilson(9, 10)
    assert 0.55 < baixo < 0.6 and 0.98 < alto <= 1
    assert metricas.wilson(0, 0) == (0.0, 0.0)
    assert metricas.percentil([1, 2, 3, 4, 5], 0.5) == 3


def test_reimportar_mesma_rodada_nao_duplica(con, tmp_path):
    arq = jsonl(tmp_path, [caso("a", "v1", "2026-01-01 10:00", c, True) for c in "xyz"])
    banco.importar_jsonl(con, arq)
    banco.importar_jsonl(con, arq)
    (r,) = metricas.rodadas(con, "a")
    assert r.total == 3 and r.acertos == 3


def test_regressao_de_acerto_custo_e_tempo(con, tmp_path):
    linhas = [caso("a", "v1", "2026-01-01 10:00", c, True) for c in "abcdefghij"]
    linhas += [caso("a", "v2", "2026-01-02 10:00", c, c not in "ab", custo=0.006, segundos=9.0) for c in "abcdefghij"]
    banco.importar_jsonl(con, jsonl(tmp_path, linhas))
    v1, v2 = metricas.rodadas(con, "a")
    problemas = " | ".join(metricas.comparar(v1, v2))
    assert "a, b" in problemas or "a,b" in problemas.replace(" ", "")
    assert "custo" in problemas.lower() and "p95" in problemas.lower()


def test_sem_regressao_quando_melhora(con, tmp_path):
    linhas = [caso("a", "v1", "2026-01-01 10:00", c, c != "a") for c in "abcd"]
    linhas += [caso("a", "v2", "2026-01-02 10:00", c, True) for c in "abcd"]
    banco.importar_jsonl(con, jsonl(tmp_path, linhas))
    assert metricas.comparar(*metricas.rodadas(con, "a")) == []


def test_instaveis(con, tmp_path):
    linhas = []
    for i, passou in enumerate([True, False, True, False]):
        linhas += [caso("a", f"v{i}", f"2026-01-0{i + 1} 10:00", "oscila", passou),
                   caso("a", f"v{i}", f"2026-01-0{i + 1} 10:00", "firme", True)]
    banco.importar_jsonl(con, jsonl(tmp_path, linhas))
    assert metricas.instaveis(metricas.rodadas(con, "a")) == {"oscila": 3}


def test_importa_formato_do_agente_sql(con):
    banco.importar_agente_sql(con, EX / "agente-sql-resultado.json", "v7", "m", "2026-12-15 21:10", usd_por_milhao_tokens=4.0)
    (r,) = metricas.rodadas(con, "agente-sql-vendas")
    assert (r.acertos, r.total) == (10, 11)
    assert r.custo_total and r.custo_total > 0


def test_custo_zero_nao_quebra_custo_por_acerto(con, tmp_path):
    banco.importar_jsonl(con, jsonl(tmp_path, [caso("local", "v1", "2026-01-01 10:00", "x", True, custo=0.0)]))
    (r,) = metricas.rodadas(con, "local")
    assert r.custo_por_acerto == 0


def test_checar_sai_com_erro_na_regressao(tmp_path, capsys):
    db = tmp_path / "c.db"
    linhas = [caso("a", "v1", "2026-01-01 10:00", c, True) for c in "abcd"]
    linhas += [caso("a", "v2", "2026-01-02 10:00", c, c != "a") for c in "abcd"]
    assert main(["--banco", str(db), "importar", str(jsonl(tmp_path, linhas))]) == 0
    assert main(["--banco", str(db), "checar", "a"]) == 1
    assert "REGRESSÃO" in capsys.readouterr().out


def test_demo_gera_painel_com_alerta(tmp_path):
    saida = tmp_path / "painel.html"
    assert main(["demo", "--saida", str(saida)]) == 0
    html = saida.read_text(encoding="utf-8")
    assert "agente-sql-vendas" in html and "pedido-email-n8n" in html
    assert "Regressão na última rodada" in html and "otif_2026" in html
    assert html.count("<svg") == 6


def test_grafico_sem_dado():
    assert "Sem dado" in painel.linha_svg([None, None], ["v1", "v2"], "#000", "{}")
