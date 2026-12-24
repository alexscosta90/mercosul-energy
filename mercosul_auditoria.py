"""Conciliações por chave para o recorte anual de quatro países."""

import hashlib
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from mercosul_bronze import CAMPOS
from mercosul_landing import PAISES, REFERENCIA, validar, validar_id


def conferir_captura(landing, pais, codigo, linhas):
    """Compara a resposta de um país somente com as linhas da mesma captura."""
    validar_id(codigo)
    assert pais in PAISES and linhas, f"Captura ausente: {pais}/{codigo}"
    pasta = f"pais={pais}"
    raiz = Path(landing)
    arquivo = raiz / "capturas" / pasta / f"{codigo}.json"
    if codigo == "legado":
        arquivo = raiz / pasta / "generation_2000_2025.json"
    conteudo = arquivo.read_bytes()
    digest = hashlib.sha256(conteudo).hexdigest()
    dados = json.loads(conteudo)
    api = dados["stats"]["number_of_records"]
    total = len(dados["data"])
    primeira = linhas[0]
    chaves, timestamp, ultimo = validar(
        conteudo, pais, primeira["inicio"], primeira["fim"], primeira["ultimo_ano"]
    )
    assert api == total == len(linhas), f"{pais}: API={api}, Landing={total}, Bronze={len(linhas)}"
    originais = {(pais, str(r["date"]), r["series"]): r for r in dados["data"]}
    for r in linhas:
        chave = (r["entity_code"], str(r["date"]), r["series"])
        assert chave in chaves, f"Chave duplicada ou inesperada na Bronze: {chave}"
        chaves.remove(chave)
        assert (r["captura_id"], r["pais"], r["sha256"], r["arquivo_origem"]) == (
            codigo, pais, digest, str(arquivo)
        ), f"Origem divergente: {chave}"
        assert (r["registros"], r["extraido_em"], r["ultimo_ano"], r["inicio"], r["fim"]) == (
            total, timestamp, ultimo, primeira["inicio"], primeira["fim"]
        ), f"Metadados divergentes: {chave}"
        assert all(r[k] == originais[chave][k] for k in CAMPOS), f"Conteúdo divergente: {chave}"
    return dict(pais=pais, api=api, landing=total, bronze=len(linhas), diferenca=len(linhas) - total)


def por_chave(linhas, nome, dimensao=None):
    indice = {}
    for r in linhas:
        chave = (r["entity_code"], r["ano"])
        if dimensao:
            chave += (r[dimensao],)
        assert None not in chave and chave not in indice, f"{nome}: chave nula ou duplicada {chave}"
        indice[chave] = r
    return indice


def conferir_silver(silver, vigentes):
    atual = por_chave(silver, "Silver", "series")
    esperada = por_chave(vigentes, "Bronze vigente", "series")
    assert atual.keys() == esperada.keys(), "Cobertura divergente entre Bronze vigente e Silver"
    negativas = acima = 0
    for chave, r in atual.items():
        origem = esperada[chave]
        assert None not in r.values(), f"Nulo na Silver: {chave}"
        assert r["extraido_em"] <= origem["extraido_em"], f"Timestamp futuro: {chave}"
        # O MERGE mantém o timestamp anterior se o conteúdo não mudou.
        assert all(r[k] == v for k, v in origem.items() if k != "extraido_em"), f"Versão divergente: {chave}"
        if r["generation_twh"] < 0:
            assert r["series"] == "Net imports", f"Energia negativa inválida: {chave}"
            negativas += 1
        if r["share_of_generation_pct"] > 100:
            assert r["series"] == "Demand", f"Participação inválida: {chave}"
            acima += 1
    print(f"Silver: {len(atual)} chaves | Net imports negativos: {negativas} | Demand > 100%: {acima}")
    return atual


def conferir_gold(silver, gold):
    """Confere os fatos energéticos por país e ano, sem compensar diferenças entre países."""
    anos = {(p, a) for p, a, _ in silver}
    referencia = {(p, a) for p in PAISES for a in range(REFERENCIA[0], REFERENCIA[1] + 1)}
    assert referencia <= anos, f"País/ano ausente: {referencia - anos}"
    matriz = por_chave(gold["matriz_eletrica"], "matriz_eletrica", "fonte")
    fontes = {k for k, r in silver.items() if not r["is_aggregate_series"] and k[2] != "Net imports"}
    assert matriz.keys() == fontes, "Cobertura divergente na matriz"
    soma = defaultdict(Decimal)
    for chave, r in matriz.items():
        assert all(r[k] == silver[chave][k] for k in ("entity", "generation_twh", "share_of_generation_pct")), chave
        soma[chave[:2]] += r["generation_twh"]
    assert soma.keys() == anos, "País/ano sem fontes individuais"

    medidas = {
        "evolucao_renovaveis": {"renovaveis": "Renewables", "fosseis": "Fossil", "geracao_total": "Total generation"},
        "balanco_eletrico": {"geracao_total": "Total generation", "demanda": "Demand", "importacao_liquida": "Net imports"},
        "evolucao_solar": {"solar": "Solar"},
        "evolucao_eolica": {"eolica": "Wind"},
    }
    for nome, campos in medidas.items():
        tabela = por_chave(gold[nome], nome)
        assert tabela.keys() == anos, f"Cobertura divergente: {nome}"
        for chave, r in tabela.items():
            for coluna, serie in campos.items():
                origem = silver.get((*chave, serie))
                assert origem and r["entity"] == origem["entity"], (nome, chave, serie)
                assert r[coluna + "_twh"] == origem["generation_twh"], (nome, chave, serie)
                if coluna + "_pct" in r:
                    assert r[coluna + "_pct"] == origem["share_of_generation_pct"], (nome, chave, serie)
    desvios = [abs(valor - silver[(*k, "Total generation")]["generation_twh"]) for k, valor in soma.items()]
    # A soma de fontes e a série Total generation já divergiam na Etapa 0.
    return dict(combinacoes=len(anos), exatas=desvios.count(0), maior_desvio=max(desvios),
                media_desvio=round(sum(desvios) / len(desvios), 4), matriz_twh=sum(soma.values()))
