# Painel de qualidade dos agentes

Eu tenho dois agentes no portfólio: o [agente-sql-vendas](https://github.com/Totishuro/agente-sql-vendas), que responde perguntas de vendas em SQL, e o [pedido-email-n8n](https://github.com/Totishuro/pedido-email-n8n), que lê e-mail de pedido e lança no ERP. Os dois têm um conjunto de casos de avaliação. Só que rodar a avaliação uma vez não diz muito. O que eu queria ver é como acerto, custo e tempo mudam de uma versão para outra, e ser avisado quando uma mudança de prompt ou de modelo piora alguma coisa.

Este projeto guarda cada rodada de avaliação num SQLite, gera um painel em HTML e tem um comando `checar` que sai com erro quando a última rodada regrediu, para travar o CI.

## O que o painel mostra

- **Acerto por versão**, com intervalo de confiança de 95% (Wilson). Com 11 casos, 91% e 100% estão dentro do mesmo intervalo, e o painel deixa isso visível.
- **Custo por acerto**: custo da rodada dividido pelos casos certos. Um modelo maior que acerta tudo pode sair mais caro por acerto que um médio que erra um.
- **Tempo p95 por caso**.
- **Alerta de regressão** contra a rodada anterior: caso que passava e agora falha, queda de acerto acima de 5 p.p., custo 20% maior, p95 30% maior. Os limites mudam por parâmetro.
- **Casos instáveis**: os que alternam entre passar e falhar ao longo das versões. Normalmente é pergunta ambígua ou teste frágil, e vale olhar antes de culpar o modelo.

## Como rodar

Só usa a biblioteca padrão do Python (3.10+).

```bash
python -m qualidade demo            # banco temporário com os exemplos -> saida/painel.html
```

Com dados próprios:

```bash
# resultado do agente-sql-vendas (evals/resultado.json)
python -m qualidade importar ../agente-sql-vendas/evals/resultado.json --formato agente-sql \
    --versao v8 --modelo meu-modelo --usd-por-milhao 4

# qualquer agente, uma linha JSON por caso
python -m qualidade importar rodada.jsonl

python -m qualidade checar agente-sql-vendas   # exit 1 se regrediu
python -m qualidade painel                      # saida/painel.html
```

Formato do JSONL (uma linha por caso):

```json
{"agente": "pedido-email-n8n", "versao": "v4", "modelo": "qwen2.5:7b", "data": "2026-12-10 20:50",
 "caso": "pedido_graxa", "passou": true, "tokens": 2010, "segundos": 12.4, "custo_usd": 0}
```

Importar a mesma rodada de novo (mesmo agente, versão e data) substitui a anterior, não duplica.

## Dados de exemplo

O histórico em `exemplos/` é **inventado** para mostrar o painel funcionando. Os nomes dos casos são os mesmos dos dois projetos, mas acertos, tokens, tempos e custos foram gerados por `exemplos/gerar_historico.py`. O cenário: o agente SQL vai de v1 a v6, a v4 troca para um modelo maior (acerta tudo, mas fica mais caro e lento), a v5 volta para o médio e quebra dois casos, a v6 corrige. A v7 importada pelo `demo` quebra `otif_2026` de novo, então o painel abre com alerta. O agente de pedidos roda num modelo local, por isso o custo é zero.

## Testes

```bash
pip install pytest
pytest
```

## Estrutura

```
qualidade/banco.py      SQLite e importadores
qualidade/metricas.py   Wilson, percentis, comparação entre rodadas, casos instáveis
qualidade/painel.py     HTML com gráficos em SVG
exemplos/               histórico inventado + resultado no formato do agente SQL
```
