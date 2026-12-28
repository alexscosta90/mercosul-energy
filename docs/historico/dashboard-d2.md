# Mercosul Energy Analytics · Plano visual e analítico

**D2 · Proposta histórica** — referência v1.0.0, dados anuais de geração elétrica de 2000 a 2025. A unidade de energia é TWh. Os quatro países da seleção inicial são os cobertos pelo snapshot. O recorte não representa necessariamente todos os membros do Mercosul.

O desenho original foi preservado para consulta. Veja as cinco páginas atuais na [documentação do dashboard](../../dashboard/README.md).

## Experiência comum

O leitor começa com a dimensão do sistema elétrico, identifica a composição da matriz elétrica, examina a mudança de fontes e compara o ritmo de expansão. O balanço explica a diferença entre geração e demanda. A navegação permite entrar diretamente em qualquer pergunta.

### Esboço do panorama em tela ampla

```text
 Mercosul Energy Analytics     Panorama energético                 Dados até 2025
 ────────────────────────────────────────────────────────────────────────────────
 Panorama          Países [Todos · 4]   Período [2000 ── 2025]   Limpar filtros
 Matriz elétrica e transição   Qual é a escala do sistema elétrico selecionado em 2025?
 Solar e eólica    Geração          Demanda          Renováveis     Saldo líquido
 Balanço           974,80 TWh       982,75 TWh       79,27%         +7,95 TWh
 Proporcional                                                       Importação
                   ┌────────────────────────────────┐ ┌────────────────────────┐
                   │ Geração e demanda · TWh        │ │ Geração por país       │
                   │ Séries anuais da seleção       │ │ BRA  █████████ 763,67  │
                   │                                │ │ ARG  ██        153,73  │
                   │                                │ │ PRY  ▌          45,40  │
                   │                                │ │ URY  ▏          12,00  │
                   └────────────────────────────────┘ └────────────────────────┘
                   Ver dados e método   ·   Ember   ·   v1.0.0   ·   24/12/2026 UTC
```

Valores acima conferidos no snapshot. Os cartões mostram o último ano do intervalo, nunca a soma automática dos anos. Cada título informa ano, abrangência e unidade. Exibir uma comparação secundária somente quando a referência temporal estiver explícita.

### Identidade e acessibilidade

| Papel | Cor ou regra |
|---|---|
| Fundo, painéis, bordas | `#0B1120`, `#152033`, `#304159` |
| Texto principal, secundário | `#F1F5F9`, `#B8C6DA` |
| Foco, seleção, geração total | `#00D4FF` com texto escuro em preenchimento sólido |
| Demanda, renováveis, fósseis | `#F1F5F9` tracejado, `#36D399`, `#F58C68` |
| Solar, eólica, hidráulica | `#FFD166`, `#928BFF`, `#38BDF8` |
| Bioenergia, outras renováveis, nuclear | `#54D68A`, `#2DD4BF`, `#E99AEF` |
| Carvão, gás, outros fósseis | `#94A3B8`, `#FB923C`, `#E87979` |
| Argentina, Brasil, Paraguai, Uruguai | `#7DD3FC`, `#4ADE80`, `#FB8197`, `#C4B5FD` |
| Saldo assinado | Importação em âmbar à direita, exportação em turquesa à esquerda, zero em cinza |

Usar uma dimensão de cor por gráfico. Se a cor identifica país, separar as fontes em painéis ou por traço. Se identifica fonte, colocar os países no eixo ou em pequenos múltiplos. Fixar as cores por código ISO e nome canônico, sem reordená-las após filtros. Categorias novas recebem cor estável, símbolo e rótulo até revisão da paleta.

Tipografia sem serifa, números tabulares, títulos de 24–28 px, KPIs de 28–34 px e rótulos de 14–16 px. Grade de 8 px, respiro de 16–24 px, bordas finas, sem brilho ou animação automática. Validar contraste de texto normal ≥ 4,5:1 e foco visível na D3. Diferenciar séries também por rótulos, sinais e traços. Formato pt-BR com duas casas na leitura e precisão original na tabela. Evitar mostrar zero quando um valor pequeno é positivo.

### Navegação, filtros e interação

- Menu lateral com as cinco páginas. Manter países e intervalo ao navegar. Fonte, medida, ordenação e comparador pertencem à página. Oferecer restauração global e limpeza local.
- Ler anos, países e fontes das chaves distintas dos Parquet validados. Usar código ISO como identidade e rótulo localizado, com nome original como alternativa. Mostrar apenas combinações disponíveis, distinguindo ausência de uma linha de valor observado igual a zero.
- Iniciar com todos os países e o último ano comum completo. Na evolução proporcional, o intervalo global define os anos inicial e final.
- Exibir cobertura por ano. Se faltar um país, sinalizar cobertura parcial e suspender o agregado comparável. Não comparar somas de grupos diferentes. Com seleção vazia, solicitar ao menos um país. Com ano único, ocultar métricas entre extremos e manter a comparação anual quando houver ano anterior.
- Plotly com dicas sincronizadas por ano em séries temporais, seleção por clique ou toque e ação “Restaurar”. Selecionar visualmente uma série destaca o contexto. Só uma alteração explícita de filtro recalcula KPIs. Legendas não alteram denominadores. Oferecer tabela acessível com os mesmos filtros e unidades.
- Faixa de procedência em todas as páginas com link para Ember, período efetivo, versão e data UTC de criação do snapshot. Diferenciar atualização do arquivo e último ano disponível. Não inferir a data de publicação da Ember a partir da execução local.

## Cinco páginas

### 1 · Panorama energético

**Pergunta** — Qual é a escala do sistema elétrico e como evoluíram a geração e a demanda de eletricidade?

- **Origem** — `balanco_eletrico` para geração G, demanda D e importação líquida I. `evolucao_renovaveis` para renováveis R e seu denominador. Conferir totais antes de combinar por país e ano.
- **Cartões** — ΣG, ΣD, participação renovável na matriz elétrica e ΣI com sinal e classificação, no ano final.
- **Visual principal** — linhas de geração e demanda no mesmo eixo TWh, com pontos anuais e distância informada na dica. À direita, barras horizontais ordenadas por geração nacional. Para país único, substituir ranking por evolução do saldo.
- **Filtros** — países, intervalo e medida do ranking. Mapa coroplético opcional somente para participação renovável nacional, escala fixa 0–100%, áreas sem dados em cinza. Com quatro países, o ranking dá precisão e evita que a área física determine a leitura. Não usar mapa para TWh absolutos.
- **Celular** — KPIs em duas colunas, ranking antes das linhas e mapa omitido. Exibir os valores do ranking no eixo ou na tabela.

### 2 · Matriz elétrica e transição energética

**Pergunta** — Quais fontes predominam na geração elétrica e onde a participação renovável mais mudou?

- A composição da matriz elétrica usa `matriz_eletrica` e a geração total publicada em `evolucao_renovaveis`. O ano de referência controla as barras empilhadas em % ou TWh, os três indicadores e os perfis nacionais.
- A seleção de fontes mantém o denominador nacional. Os perfis mostram a fonte dominante, seu peso, a parcela renovável e a quantidade de fontes com geração positiva na matriz elétrica completa.
- A transição energética é analisada como transformação da matriz elétrica. O gráfico horizontal conecta a participação renovável inicial (círculo vazado) à final (ponto preenchido). Cada país conserva sua cor. A ordem é decrescente pela diferença final menos inicial em pontos percentuais.
- O período global define os extremos. O tooltip mostra `renovaveis_pct` e `renovaveis_twh` nos dois anos. Valores iguais sobrepõem os marcadores. Ano único requer ampliar o intervalo. Dados ausentes ou geração total zero deixam a variação indefinida.

### 3 · Solar e eólica

**Pergunta** — Como evoluíram a geração elétrica e a participação solar e eólica na matriz elétrica de cada país?

- **Origem** — `evolucao_solar` e `evolucao_eolica`, cada qual com uma linha por país e ano. Complementar com G para participações conjuntas e regionais.
- **Cartões** — solar em TWh, eólica em TWh, participação combinada 100 × Σ(S + W) / ΣG e expansão conjunta entre extremos em TWh.
- **Visual principal** — dois painéis de linhas de geração com a mesma escala e cores por país. Cabeçalhos amarelo e violeta identificam as tecnologias. Barras agrupadas por país com ΔTWh de cada tecnologia, incluindo quedas. Em um país, sobrepor as duas séries com cores por tecnologia.
- **Filtros** — países, período e destaque solar/eólica/ambas. O destaque não muda o significado do KPI combinado. Exibir valores inicial e final na dica. Separar essa leitura de volume da comparação relativa da página 6.
- **Celular** — painéis empilhados e barras horizontais. Uma tecnologia por vez quando o espaço limitar a comparação.

### 4 · Balanço elétrico

**Pergunta** — Quais países importam ou exportam eletricidade em termos líquidos e quanto o saldo representa da demanda?

- **Origem** — `balanco_eletrico`, campos `geracao_total_twh`, `demanda_twh`, `importacao_liquida_twh` e `classificacao`.
- **Cartões** — ΣG, ΣD, ΣI e saldo relativo 100 × ΣI / ΣD. I positivo indica importação líquida, negativo indica exportação e zero indica equilíbrio. Reclassificar o agregado pelo sinal do total.
- **Visual principal** — barras divergentes por país centradas em zero. Abaixo, heatmap de saldo histórico com escala simétrica em torno de zero e cores distintas de ausência. Em país único, linha de I com referência zero. A tabela de apoio contém G, D, I e classificação.
- **Filtros** — países, período e unidade TWh ou % da demanda. Filtro de classificação restringe apenas o ranking do ano final, com aviso visível. Não inferir contrapartes ou fluxos bilaterais a partir de saldos líquidos.
- **Celular** — manter as barras assinadas e substituir o heatmap por série do país selecionado. Não depender apenas da cor.

### 5 · Evolução proporcional

**Pergunta** — Quais países cresceram mais em relação à própria base e qual foi a variação da participação na matriz elétrica?

- **Origem** — volumes anuais de `evolucao_solar`, `evolucao_eolica` e `evolucao_renovaveis`. A base é o primeiro ano selecionado, mesmo quando seu volume é zero ou ausente.
- **Cartões** — crescimento acumulado, CAGR, crescimento absoluto e variação de participação em p.p. Para geração total, o quarto indicador é o volume final. Agregar os volumes antes das razões e exigir os mesmos países.
- **Gráficos** — índice base 100, comparação de crescimento relativo e absoluto em escalas independentes e variação da participação na matriz elétrica nacional, quando aplicável.
- **Detalhes** — variações anuais entre anos consecutivos no intervalo, tabela de volumes e método de cálculo. N/D sinaliza indicadores indefinidos.

## Contrato de cálculo

Cada soma abaixo cobre os mesmos países num único ano. Para o período, a e b são os anos inicial e final, t é o ano observado, X é a geração elétrica de uma fonte e P é a participação em escala 0–100.

| Medida | Fórmula e condição |
|---|---|
| Participação nacional | Usar o campo percentual Gold quando existente. Para novas combinações, 100 × X / G |
| Participação regional | 100 × ΣX / ΣG, com G contado uma vez por país e ano |
| Ganho absoluto | Xᵦ − Xₐ em TWh. Na comparação anual, usar o campo Gold `crescimento_twh` |
| Crescimento percentual | 100 × (Xᵦ / Xₐ − 1). Anual usa o ano imediatamente anterior. Acumulado Gold usa a = 2020 |
| CAGR | 100 × ((Xᵦ / Xₐ)^(1 / (b − a)) − 1). Exige b > a, base positiva e final não negativo. Final zero com base positiva resulta em −100% |
| Pontos percentuais | Pᵦ − Pₐ, sem nova multiplicação por 100. No indicador Gold, a = 2020 |
| Índice base 100 | 100 × Xₜ / Xₐ para t ≥ a na aba Evolução proporcional. Igual a 100 no ano-base quando definido |
| Saldo líquido | Usar I publicado. Conferir D ≈ G + I. Não substituir I pela diferença arredondada |
| Saldo relativo | 100 × ΣI / ΣD. Preservar o sinal, inclusive para exportadores |

- **Escopo** — calcular indicadores regionais a partir das somas antes da divisão. Nunca somar índices ou tirar média simples de percentuais nacionais. Para múltiplos anos explicitamente acumulados, usar a razão das somas sobre os mesmos pares país-ano.
- **Chaves** — validar unicidade de `entity_code, ano, fonte` na matriz e `entity_code, ano` nas demais. Agregar a matriz antes de combiná-la com totais anuais. Ler G apenas de uma origem em cada cálculo. Ao combinar solar e eólica, não repetir G nem somar crescimentos percentuais.
- **Tempo** — calcular defasagens antes de filtrar o intervalo exibido. A Gold usa a observação anterior disponível. Se faltar o ano anterior exato, indicar lacuna e não apresentar a diferença como anual. Não interpolar. Manter população comparável nos extremos.
- **Nulos** — apresentar “—” com motivo visível, como “base zero”, “sem ano anterior”, “sem cobertura”. Não ligar lacunas no gráfico. Uma base de geração zero invalida razões, mas uma participação inicial de 0% admite variação em p.p. Uma linha ausente não comprova geração zero.
- **Precisão** — DuckDB preserva os decimais do Parquet. Arredondar apenas na exibição de medidas novas. Nas demais abas, preservar os percentuais nacionais publicados.
- **Evolução proporcional** — recalcular as participações a partir dos volumes em TWh, inclusive para um país. As diferenças em p.p. podem divergir dos campos publicados na Gold com base em 2020. Arredondar somente na exibição. Em ano único, não apresentar CAGR ou variação anual.

## Responsividade e atualização

| Largura de referência | Composição |
|---|---|
| A partir de 1200 px | Menu lateral aberto, quatro KPIs em linha, gráfico principal com 2/3 e comparação com 1/3 |
| 768–1199 px | Menu recolhível, KPIs 2 × 2, gráficos em largura total quando houver risco de compressão |
| Abaixo de 768 px | Navegação e filtros recolhíveis, resumo dos filtros sempre visível, uma coluna de gráficos, cartões em uma coluna se necessário |

Na D3, testar 360, 768 e 1440 px, toque e teclado. Reduzir a densidade dos rótulos, preservar as observações e permitir acesso aos valores sem hover. Evitar rolagem horizontal da página. Tabelas largas ficam em área própria.

A proposta usa [navegação do Streamlit](https://docs.streamlit.io/develop/api-reference/navigation/st.navigation), DuckDB para leitura e agregações, Plotly para interação e uv para dependências. A pasta de dados ativa será indicada por configuração independente das páginas. Cada versão terá manifesto, cinco Parquet e SHA256SUMS. Validar checksums, colunas e tipos, chaves, cobertura, contagens e nulos contra o manifesto antes de ativar. Verificar também a compatibilidade com os campos analíticos esperados. Atualizar cache por versão e hash. Em falha, manter a versão válida anterior com alerta, ou bloquear os gráficos se não houver versão íntegra.

Não fixar quatro países, 26 anos ou 1.300 linhas na aplicação. São referências de teste de v1.0.0. Descobrir fontes da matriz elétrica dinamicamente. Uma nova tecnologia sem tabela de evolução poderá aparecer na matriz, mas precisará de um contrato para integrar as análises especializadas.

## Testes de aceitação propostos para D3

| Recorte | Resultado esperado em v1.0.0 |
|---|---|
| Quatro países, 2025 | 974,80 TWh gerados, 982,75 TWh de demanda, +7,95 TWh de importação líquida |
| Renováveis, 2025 | 772,74 / 974,80 × 100 = 79,27%. A média simples de 79,68% deve ser rejeitada |
| Solar BRA, 2020–2025 | 10,75 → 88,02 TWh, +77,27 TWh, +718,79%, índice 818,79, CAGR 52,28%, +9,82 p.p. pelos volumes (+9,81 p.p. na Gold) |
| Eólica PRY, 2020–2025 | Base zero, índice, crescimento relativo e CAGR indefinidos. Variação de participação de 0,00 p.p. |
| Eólica URY, 2020–2025 | −11,13% em geração e +0,20 p.p. pelos volumes (+0,18 p.p. na Gold), sinais distintos |
| Ausência e zero | Outras renováveis sem linha para ARG e BRA e com zero registrado para PRY e URY |
| Reconciliação | Desvios máximos observados de 0,02 TWh entre fontes e G e 0,01 TWh no balanço. Exibir diferenças sem ajustar os originais |
| Troca de versão | Filtros atualizados, cache renovado e origem visível. Checksum inválido impede ativação |

## Redistribuição e crédito

A seção *License and Attribution* da [documentação da API Ember](https://api.ember-energy.org/v1/docs) identifica os dados como [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). A licença permite compartilhar e adaptar com atribuição, link da licença e indicação das alterações. Preservar os avisos aplicáveis e referências da fonte. Não impor restrições adicionais ou sugerir endosso da Ember.

**Texto de atribuição proposto**

> Dados anuais de geração elétrica de [Ember](https://ember-energy.org/data/api/), sob [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Mercosul Energy Analytics selecionou países e anos, transformou os dados em tabelas analíticas e calculou indicadores derivados. Snapshot v1.0.0, gerado em 24/12/2026 UTC, com dados até 2025.

Gerar versão, recorte e datas a partir do manifesto. Para uma futura publicação aprovada, acompanhar os cinco Parquet Gold com o manifesto, checksums e crédito em arquivo próprio, README e tela de origem. Separar a licença de dados da licença de código. Manter fora do Git arquivos brutos, backups, credenciais, checkpoints e ensaios sintéticos. A D2 não publica arquivos nem altera regras de exclusão.
