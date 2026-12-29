"""Consultas analíticas anuais. A única tabela de origem é a Silver."""

SILVER = "{catalogo}.silver.generation"

# Como se distribui a geração entre as fontes individuais?
MATRIZ = f"""
SELECT entity_code, entity, ano, series AS fonte, generation_twh, share_of_generation_pct
FROM {SILVER}
WHERE is_aggregate_series = false AND series <> 'Net imports'
"""

# Como evoluem a geração renovável, a fóssil e a participação das renováveis?
RENOVAVEIS = f"""
SELECT entity_code, entity, ano,
       MAX(CASE WHEN series = 'Renewables' THEN generation_twh END) AS renovaveis_twh,
       MAX(CASE WHEN series = 'Fossil' THEN generation_twh END) AS fosseis_twh,
       MAX(CASE WHEN series = 'Total generation' THEN generation_twh END) AS geracao_total_twh,
       MAX(CASE WHEN series = 'Renewables' THEN share_of_generation_pct END) AS renovaveis_pct
FROM {SILVER}
WHERE series IN ('Renewables', 'Fossil', 'Total generation')
GROUP BY entity_code, entity, ano
"""

# Que países dependem de importações líquidas para atender à demanda?
BALANCO = f"""
WITH balanco AS (
    SELECT entity_code, entity, ano,
           MAX(CASE WHEN series = 'Total generation' THEN generation_twh END) AS geracao_total_twh,
           MAX(CASE WHEN series = 'Demand' THEN generation_twh END) AS demanda_twh,
           MAX(CASE WHEN series = 'Net imports' THEN generation_twh END) AS importacao_liquida_twh
    FROM {SILVER}
    WHERE series IN ('Total generation', 'Demand', 'Net imports')
    GROUP BY entity_code, entity, ano
)
SELECT *,
       CASE WHEN importacao_liquida_twh > 0 THEN 'Importador liquido'
            WHEN importacao_liquida_twh < 0 THEN 'Exportador liquido'
            WHEN importacao_liquida_twh = 0 THEN 'Saldo zero'
            ELSE 'Sem informacao' END AS classificacao
FROM balanco
"""


def evolucao(fonte):
    """Quanto variaram a geração e a participação da fonte em relação a 2020?"""
    serie = {"solar": "Solar", "eolica": "Wind"}[fonte]
    atual = f"{fonte}_twh"
    anterior = f"{fonte}_ano_anterior_twh"
    base = f"{fonte}_base_2020_twh"
    return f"""
    WITH historico AS (
        SELECT entity_code, entity, ano,
               generation_twh AS {atual},
               share_of_generation_pct AS {fonte}_pct,
               LAG(generation_twh) OVER (PARTITION BY entity_code ORDER BY ano) AS {anterior},
               MAX(CASE WHEN ano = 2020 THEN generation_twh END)
                   OVER (PARTITION BY entity_code) AS {base},
               MAX(CASE WHEN ano = 2020 THEN share_of_generation_pct END)
                   OVER (PARTITION BY entity_code) AS {fonte}_base_2020_pct
        FROM {SILVER}
        WHERE series = '{serie}'
    )
    SELECT *,
           CAST(ROUND({atual} - {anterior}, 4) AS DECIMAL(20,4)) AS crescimento_twh,
           CAST(ROUND(TRY_DIVIDE({atual} - {anterior}, {anterior}) * 100, 2)
                AS DECIMAL(26,2)) AS crescimento_anual_pct,
           CASE WHEN ano >= 2020 THEN
               CAST(ROUND(TRY_DIVIDE({atual}, {base}) * 100, 2) AS DECIMAL(25,2))
           END AS indice_base_100,
           CASE WHEN ano >= 2020 THEN
               CAST(ROUND((TRY_DIVIDE({atual}, {base}) - 1) * 100, 2) AS DECIMAL(26,2))
           END AS crescimento_acumulado_pct,
           CASE WHEN ano >= 2020 THEN
               CAST(ROUND({fonte}_pct - {fonte}_base_2020_pct, 2) AS DECIMAL(10,2))
           END AS evolucao_participacao_pp
    FROM historico
    """


CONSULTAS = {
    "matriz_eletrica": ("Composição anual da geração elétrica por país e fonte individual, sem dupla contagem", MATRIZ),
    "evolucao_renovaveis": ("Evolução anual da geração renovável e fóssil e participação das renováveis por país", RENOVAVEIS),
    "balanco_eletrico": ("Balanço anual entre geração, demanda e intercâmbio líquido de eletricidade por país", BALANCO),
    "evolucao_solar": ("Evolução da geração solar por país, com indicadores normalizados e ano-base 2020", evolucao("solar")),
    "evolucao_eolica": ("Evolução da geração eólica por país, com indicadores normalizados e ano-base 2020", evolucao("eolica")),
}
