"""Histórico das avaliações em SQLite e importação dos formatos de resultado."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

ESQUEMA = """
create table if not exists rodadas (
    id integer primary key,
    agente text not null,
    versao text not null,
    modelo text,
    data text not null,
    origem text,
    unique (agente, versao, data)
);
create table if not exists casos (
    rodada_id integer not null references rodadas(id) on delete cascade,
    caso text not null,
    passou integer not null,
    tokens integer,
    segundos real,
    custo_usd real,
    primary key (rodada_id, caso)
);
"""


def abrir(caminho: str | Path = "qualidade.db") -> sqlite3.Connection:
    con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row
    con.execute("pragma foreign_keys = on")
    con.executescript(ESQUEMA)
    return con


def gravar_rodada(con, agente: str, versao: str, data: str, casos: list[dict], modelo: str | None = None,
                  origem: str | None = None) -> int:
    """Grava uma rodada. Importar o mesmo arquivo de novo substitui a rodada, não duplica."""
    con.execute("delete from rodadas where agente = ? and versao = ? and data = ?", (agente, versao, data))
    rodada = con.execute(
        "insert into rodadas (agente, versao, modelo, data, origem) values (?, ?, ?, ?, ?)",
        (agente, versao, modelo, data, origem),
    ).lastrowid
    con.executemany(
        "insert into casos values (?, ?, ?, ?, ?, ?)",
        [(rodada, c["caso"], int(bool(c["passou"])), c.get("tokens"), c.get("segundos"), c.get("custo_usd")) for c in casos],
    )
    con.commit()
    return rodada


def importar_agente_sql(con, arquivo: Path, versao: str, modelo: str | None = None, data: str | None = None,
                        usd_por_milhao_tokens: float | None = None) -> int:
    """Lê o evals/resultado.json do agente-sql-vendas.

    Esse arquivo não separa token de entrada e de saída, então o custo, quando pedido,
    usa um preço médio por milhão de tokens informado por quem importa.
    """
    r = json.loads(Path(arquivo).read_text(encoding="utf-8"))
    casos = [{
        "caso": c["id"], "passou": c["passou"], "tokens": c["tokens"], "segundos": c["segundos"],
        "custo_usd": None if usd_por_milhao_tokens is None else c["tokens"] * usd_por_milhao_tokens / 1e6,
    } for c in r["casos"]]
    data = data or datetime.fromtimestamp(Path(arquivo).stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    return gravar_rodada(con, "agente-sql-vendas", versao, data, casos, modelo, str(arquivo))


def importar_jsonl(con, arquivo: Path) -> list[int]:
    """Formato genérico, uma linha por caso:
    {"agente", "versao", "modelo", "data", "caso", "passou", "tokens", "segundos", "custo_usd"}
    Linhas com o mesmo agente, versão e data formam uma rodada."""
    grupos: dict[tuple, list[dict]] = {}
    modelos: dict[tuple, str | None] = {}
    for linha in Path(arquivo).read_text(encoding="utf-8").splitlines():
        if not linha.strip():
            continue
        c = json.loads(linha)
        chave = (c["agente"], c["versao"], c["data"])
        grupos.setdefault(chave, []).append(c)
        modelos[chave] = c.get("modelo")
    return [gravar_rodada(con, a, v, d, casos, modelos[(a, v, d)], str(arquivo)) for (a, v, d), casos in grupos.items()]
