import duckdb

from src.metrics import ratio


def query(tables, countries, start, end):
    """Grão país-ano nas duas entradas. Não juntar com as linhas por fonte."""
    if not countries or end < start:
        return [], []
    with duckdb.connect() as db:
        db.register("balance", tables["balanco_eletrico"])
        db.register("mix", tables["evolucao_renovaveis"])
        db.execute(
            """
            CREATE TEMP TABLE base AS
            SELECT b.entity_code code, b.ano AS yr, b.geracao_total_twh AS g,
                   b.demanda_twh AS d, b.importacao_liquida_twh AS net,
                   m.renovaveis_twh AS r, m.renovaveis_pct AS pct,
                   b.geracao_total_twh IS DISTINCT FROM m.geracao_total_twh AS mismatch
            FROM balance b JOIN mix m USING (entity_code,ano)
            WHERE b.entity_code IN (SELECT unnest(?)) AND b.ano BETWEEN ? AND ?
        """,
            [countries, start - 1, end],
        )
        if db.execute("SELECT count(*) FROM base WHERE mismatch").fetchone()[0]:
            raise ValueError("Totais divergentes nas tabelas Gold")

        def rows(sql, args):
            c = db.execute(sql, args)
            return [dict(zip([col[0] for col in c.description], row)) for row in c.fetchall()]

        history = rows(
            """
            SELECT yr, sum(g) AS g, sum(d) AS d, sum(net) AS net, sum(r) AS r,
                   CASE WHEN sum(g)<>0 AND count(*)=1 THEN max(pct) END AS pct
            FROM base GROUP BY yr
            HAVING count(*)=? AND count(g)=count(*) AND count(d)=count(*)
              AND count(net)=count(*) AND count(r)=count(*)
            ORDER BY yr
        """,
            [len(countries)],
        )
        if len(countries) > 1:
            for row in history:
                row["pct"] = ratio(row["r"], row["g"])
        ranking = rows(
            """
            SELECT code,g,d,net,CASE WHEN g=0 THEN NULL ELSE pct END AS pct
            FROM base WHERE yr=? ORDER BY g DESC NULLS LAST,code
        """,
            [end],
        )
    return history, ranking


def select(tables, countries, sql):
    """SQL interno com seleção parametrizada. O grão de cada tabela fica explícito nas consultas."""
    with duckdb.connect() as db:
        for name, table in tables.items():
            db.register(name, table)
        c = db.execute(sql, [countries])
        fields = [col[0] for col in c.description]
        return [dict(zip(fields, row, strict=True)) for row in c.fetchall()]


def matrix_data(tables, countries):
    totals = select(
        tables,
        countries,
        """
        SELECT entity_code,ano,geracao_total_twh,renovaveis_twh,renovaveis_pct FROM evolucao_renovaveis
        WHERE entity_code IN (SELECT unnest(?))""",
    )
    sources = select(
        tables,
        countries,
        """
        SELECT entity_code,ano,fonte,generation_twh FROM matriz_eletrica
        WHERE entity_code IN (SELECT unnest(?)) ORDER BY fonte""",
    )
    return (
        {(r["entity_code"], r["ano"]): r["geracao_total_twh"] for r in totals},
        {(r["entity_code"], r["ano"], r["fonte"]): r["generation_twh"] for r in sources},
        {(r["entity_code"], r["ano"]): (r["renovaveis_twh"], r["renovaveis_pct"]) for r in totals},
    )


def annual_data(tables, countries):
    """Cada entrada já é única por país e ano. Preservar Decimal e todos os anos para bases e defasagens."""
    rows = select(
        tables,
        countries,
        """
        SELECT entity_code,ano,r.geracao_total_twh AS g,r.renovaveis_twh AS r,
            r.renovaveis_pct AS rp,r.fosseis_twh AS f,b.demanda_twh AS d,
            b.importacao_liquida_twh AS net,b.classificacao AS classe,
            b.geracao_total_twh IS DISTINCT FROM r.geracao_total_twh AS mismatch,
            s.solar_twh AS solar,s.solar_pct AS solar_p,
            s.indice_base_100 AS solar_index,s.crescimento_acumulado_pct AS solar_growth,
            s.crescimento_anual_pct AS solar_annual,s.evolucao_participacao_pp AS solar_pp,
            w.eolica_twh AS eolica,w.eolica_pct AS eolica_p,
            w.indice_base_100 AS eolica_index,w.crescimento_acumulado_pct AS eolica_growth,
            w.crescimento_anual_pct AS eolica_annual,w.evolucao_participacao_pp AS eolica_pp
        FROM evolucao_renovaveis r
        JOIN balanco_eletrico b USING (entity_code,ano)
        JOIN evolucao_solar s USING (entity_code,ano)
        JOIN evolucao_eolica w USING (entity_code,ano)
        WHERE entity_code IN (SELECT unnest(?)) ORDER BY ano,entity_code
    """,
    )
    if any(r["mismatch"] for r in rows):
        raise ValueError("Geração divergente nas tabelas Gold")
    return {(r["entity_code"], r["ano"]): r for r in rows}
