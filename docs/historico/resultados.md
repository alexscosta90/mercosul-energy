# Resultados da arquitetura anterior

Os quatro prints atuais do dashboard ficam em `docs/images/`. As oito imagens em `docs/historico/images/` pertencem à
versão anterior (commit `520d477`). O Job daquela versão tinha sete tarefas
e recarregava todo o histórico. O tempo de 3 min 37 s e as evidências abaixo
não medem o desempenho do [Job atual de oito tarefas](../arquitetura.md).

A referência da Etapa 0 preserva quatro capturas de 05/12/2026 e os snapshots
das dez tabelas. Os registros de negócio coincidem com as evidências então
disponíveis. Datas de captura da Bronze e da Silver podem diferir quando o
conteúdo permanece igual. A Silver tinha 1.716 chaves, sem duplicatas.
No histórico Delta, o primeiro MERGE inseriu 1.716 linhas e os cinco seguintes
não alteraram o destino.

## Bronze da versão anterior

| País | Registros |
|---|---:|
| Argentina | 416 |
| Brasil | 416 |
| Paraguai | 442 |
| Uruguai | 442 |

## Gold de referência

| Tabela | Registros | Objetivo |
|---|---:|---|
| matriz_eletrica | 884 | Composição da geração por fonte individual |
| evolucao_renovaveis | 104 | Evolução da geração renovável e participação |
| balanco_eletrico | 104 | Geração, demanda e intercâmbio líquido |
| evolucao_solar | 104 | Crescimento e participação da energia solar |
| evolucao_eolica | 104 | Crescimento e participação da energia eólica |

A matriz elétrica exclui séries agregadas e `Net imports` para evitar dupla contagem e separar geração de intercâmbio. As cinco tabelas somam 1.300 linhas analíticas, não 1.300 eventos independentes.

### Conciliação Silver × Gold

| Recorte equivalente | Silver (TWh) | Gold (TWh) |
|---|---:|---:|
| Matriz elétrica | 18.892,68 | 18.892,68 |
| Renováveis | 14.219,35 | 14.219,35 |
| Solar | 305,18 | 305,18 |

![Conciliação da geração renovável](images/gold_validacao.png)

Uma auditoria adicional comparou a soma das fontes individuais com `Total generation` em 104 combinações de país e ano: 73 apresentaram igualdade exata e 31 apresentaram diferenças, com desvio absoluto máximo de 0,02 TWh e médio de aproximadamente 0,0033 TWh. Os desvios são compatíveis com arredondamento, mas sua causa não foi comprovada.

## Comparação das fontes

Para comparar mercados de diferentes tamanhos, foi adotado o índice de base 100 em 2020:

`Índice = (geração no ano / geração em 2020) × 100`

As métricas de crescimento utilizam `LAG`, funções de janela e divisão segura. Quando a base é zero, o índice permanece nulo. Os indicadores normalizados são apresentados a partir de 2020, embora as tabelas preservem o histórico desde 2000.

### Energia solar

| País | 2020 (TWh) | 2025 (TWh) | Crescimento | Participação em 2025 |
|---|---:|---:|---:|---:|
| Brasil | 10,75 | 88,02 | +718,79% | 11,52% |
| Argentina | 1,77 | 5,53 | +212,43% | 3,60% |
| Paraguai | 0,01 | 0,05 | +400,00% | 0,11% |
| Uruguai | 0,46 | 0,62 | +34,78% | 5,20% |

![Evolução da geração solar](images/solar_evolucao.png)

O Brasil apresentou o maior crescimento proporcional e absoluto no recorte. O Paraguai teve crescimento percentual expressivo, mas partiu de uma base muito pequena, sensível ao arredondamento dos dados.

### Energia eólica

| País | 2020 (TWh) | 2025 (TWh) | Crescimento | Participação em 2025 |
|---|---:|---:|---:|---:|
| Brasil | 57,05 | 115,84 | +103,05% | 15,17% |
| Argentina | 9,41 | 18,63 | +97,98% | 12,12% |
| Uruguai | 5,48 | 4,87 | −11,13% | 40,56% |
| Paraguai | 0,00 | 0,00 | Não aplicável | 0,00% |

![Evolução da geração eólica](images/eolica_evolucao.png)

Brasil e Argentina aproximadamente duplicaram a geração eólica. O Uruguai manteve elevada participação da fonte mesmo com redução da geração absoluta. O Paraguai não aparece no gráfico normalizado porque a geração no ano-base é zero.

A predominância hidrelétrica e as exportações líquidas do Paraguai levantam uma hipótese de menor necessidade histórica de diversificação eólica, mas a base analisada não permite demonstrar causalidade.

## Evidências operacionais antigas

- [Execução de sete tarefas](images/pipeline_success.png)
- [Paralelismo anterior](images/pipeline_timeline.png)
- [Catálogo anterior](images/unity_catalog.png)
- [Histórico de operações Delta](images/silver_idempotencia.png) com os valores
  de `userId` e `userName` ocultos. Versões, horários e operações foram preservados.
- [Unicidade da Silver](images/silver_unicidade.png)
