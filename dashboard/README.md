# Mercosul Energy Analytics

O dashboard analisa a geração elétrica, a demanda e o intercâmbio de eletricidade.
As cinco páginas consultam somente o snapshot Gold local. Países e período são
compartilhados entre Panorama energético, Matriz elétrica e transição, Solar e
eólica, Balanço elétrico e Evolução proporcional. Unidades e séries são locais
a cada análise. Não há consultas externas para produzir gráficos ou destaques.

Na matriz elétrica, o filtro de fontes preserva o denominador da geração elétrica total.
O ano de referência define a composição da matriz elétrica e os perfis nacionais.
A transição energética é analisada pela mudança da participação renovável
na matriz elétrica entre os extremos do período global
em pontos percentuais, independentemente das fontes visíveis.
A participação solar e eólica na matriz elétrica mede
a parcela da geração elétrica nacional de cada tecnologia.
Em Evolução proporcional, a base é o primeiro ano selecionado. Os indicadores
comparam os volumes anuais da Gold sem usar os índices de base fixa.
O CAGR exige anos distintos e geração inicial positiva. Uma base zero ainda
permite calcular a diferença em TWh e a variação entre participações válidas.
Para geração total, o quarto cartão mostra o volume final.

## Executar a partir da raiz do repositório

```powershell
uv sync --project dashboard --locked --python 3.12
uv run --project dashboard --locked streamlit run dashboard/app.py
```

Execute os comandos na raiz para carregar o tema de `.streamlit/config.toml`.
O uv usa o projeto e o lock em `dashboard/`. A primeira sincronização baixa as dependências.

## Publicar no Streamlit Community Cloud

Selecione o repositório GitHub e a branch aprovada. Informe `dashboard/app.py`
como arquivo de entrada e escolha Python 3.12 nas configurações avançadas.
Deixe **Secrets** vazio. A aplicação lê os dados locais e dispensa Databricks
e acesso à API Ember.

## Conferir a instalação

```powershell
uv run --project dashboard --locked pytest -q dashboard/tests
uv run --project dashboard --locked ruff check dashboard
uv run --project dashboard --locked ruff format --check dashboard
```

## Dados e interpretação

A versão padrão é `dashboard/data/v1.0.0`. O Git preserva os Parquet como binários
e mantém o manifesto e `SHA256SUMS` em LF. O aplicativo verifica hashes, schemas,
chaves, nulos, contagens e cobertura. Em caso de divergência, recupere os arquivos
homologados sem recalcular hashes para contornar a validação.

Para atualizar os dados, preserve a versão anterior e crie `dashboard/data/vX.Y.Z/`
com os cinco Parquet Gold homologados, `manifest.json`, `SHA256SUMS` e `ATTRIBUTION.md`.
Replique as regras seletivas de `.gitignore` e `.gitattributes` para a nova versão.
Valide localmente com a variável de ambiente `MERCOSUL_SNAPSHOT` definida como
`vX.Y.Z` e confira as cinco páginas. Para publicar a versão aprovada como padrão,
atualize o valor padrão em `dashboard/app.py`.

Nas demais páginas, os cartões representam o último ano selecionado. Participações regionais
usam a razão das somas. O saldo vem da Gold e pode diferir ligeiramente
da subtração entre demanda e geração por arredondamento. Um valor ausente
ou uma divisão por zero aparece como traço ou aviso de cobertura.

Dados anuais de eletricidade da [Ember](https://ember-energy.org/data/api/) sob
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), selecionados,
consolidados e transformados em cinco tabelas analíticas. Consulte os
[créditos e alterações](data/v1.0.0/ATTRIBUTION.md).
Contornos de [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/)
em domínio público, recortados para a América do Sul a partir do
[arquivo de países 1:110m](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_110m_admin_0_countries.geojson).
Só as geometrias disponíveis são coloridas no mapa. A tabela e o ranking
preservam os países selecionados mesmo sem geometria.

[Proposta histórica de design e análise (D2)](../docs/historico/dashboard-d2.md)
