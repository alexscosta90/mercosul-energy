"""Capturas anuais da Ember. O diretório capturas/ contém somente respostas HTTP."""

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import requests


PAISES = ["BRA", "ARG", "PRY", "URY"]
REFERENCIA = (2000, 2025)
# Cobertura da carga histórica de referência, sem impor séries a revisões parciais.
SERIES_REFERENCIA = {
    "Bioenergy", "Clean", "Coal", "Demand", "Fossil", "Gas", "Hydro",
    "Hydro, bioenergy and other renewables", "Net imports", "Nuclear",
    "Other fossil", "Renewables", "Solar", "Total generation", "Wind", "Wind and solar",
}
API = "https://api.ember-energy.org/v1/electricity-generation/yearly"


@dataclass(frozen=True)
class Pedido:
    pais: str
    modo: str
    inicio: int
    fim: int
    janela: int = 2
    acao: str = "recaptura"
    origem: str = ""

    def __post_init__(self):
        if self.pais not in PAISES or self.modo not in ("inicial", "incremental", "reprocessamento"):
            raise ValueError("País ou modo inválido.")
        if not 1000 <= self.inicio <= self.fim <= 9999 or self.janela < 1:
            raise ValueError("Período ou janela inválidos.")
        if self.acao == "replay":
            if self.modo != "reprocessamento":
                raise ValueError("Replay exige reprocessamento.")
            validar_id(self.origem)
        elif self.acao != "recaptura" or self.origem:
            raise ValueError("Informe a origem apenas no replay.")

def validar_id(valor):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,99}", valor):
        raise ValueError("Identificador de captura inválido.")


def validar_referencia(pais, chaves):
    series = SERIES_REFERENCIA.copy()
    if pais in ("PRY", "URY"):
        series.add("Other renewables")
    esperadas = {(pais, str(ano), serie)
                 for ano in range(REFERENCIA[0], REFERENCIA[1] + 1) for serie in series}
    if not esperadas.issubset(chaves):
        raise ValueError("Faltam chaves da referência acadêmica.")


def periodo(pedido, ultimo, ano_atual):
    if pedido.modo != "incremental":
        return pedido.inicio, pedido.fim
    if ultimo is None or not pedido.inicio <= ultimo <= ano_atual:
        raise ValueError("Sem histórico válido para a janela. Verifique a carga inicial.")
    return max(pedido.inicio, ultimo - pedido.janela + 1), ano_atual


def consultar_ember(pais, inicio, fim, chave):
    params = dict(entity_code=pais, start_date=str(inicio), end_date=str(fim),
                  is_aggregate_entity="false", include_all_dates_value_range="false",
                  api_key=chave)
    try:
        resposta = requests.get(API, params=params, timeout=30)
    except requests.RequestException:
        raise RuntimeError("Falha de comunicação com a API Ember") from None
    if resposta.status_code != 200:
        raise RuntimeError(f"Erro HTTP: {resposta.status_code}")
    if chave and chave.encode() in resposta.content:
        raise ValueError("Resposta não pode ser armazenada com a credencial.")
    return resposta.content


def validar(conteudo, pais, inicio, fim, obrigatorio_ate):
    try:
        dados = json.loads(conteudo)
        stats, registros = dados["stats"], dados["data"]
        datetime.fromisoformat(stats["timestamp"].replace("Z", "+00:00"))
    except (KeyError, TypeError, AttributeError, ValueError):
        raise ValueError("Resposta JSON ou timestamp inválido.") from None
    if not registros or stats["number_of_records"] != len(registros):
        raise ValueError("Resposta vazia ou contagem divergente.")
    consulta = stats.get("query_parameters_used", {})
    if consulta and any(consulta.get(k) != [v] for k, v in (
        ("entity_code", pais), ("start_date", str(inicio)), ("end_date", str(fim))
    )):
        raise ValueError("Parâmetros da resposta divergem do pedido.")
    chaves = set()
    anos = set()
    for r in registros:
        ano = int(r["date"])
        if (r["entity_code"] != pais or not inicio <= ano <= fim
                or str(ano) != str(r["date"]) or not r["series"]):
            raise ValueError("Registro fora do país, período ou série esperados.")
        chaves.add((pais, str(ano), r["series"]))
        anos.add(ano)
    if len(chaves) != len(registros):
        raise ValueError("Chave duplicada na captura.")
    # A Ember pode ainda não ter publicado os anos no fim da janela.
    if max(anos) < obrigatorio_ate or anos != set(range(inicio, max(anos) + 1)):
        raise ValueError("Captura incompleta ou com lacunas.")
    return chaves, stats["timestamp"], max(anos)


def gravar_exclusivo(caminho, conteudo):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    try:
        with caminho.open("xb") as arquivo:
            arquivo.write(conteudo)
    except FileExistsError:
        # Dois retries simultâneos só podem aceitar o mesmo conteúdo.
        pass
    if caminho.read_bytes() != conteudo:
        raise ValueError("Conflito ou gravação incompleta. Arquivo preservado.")


def capturar(landing, pedido, captura_id, obter_chave, ultimo_bronze=None):
    """Reutiliza capturas por país e ID. O segredo só é lido em uma nova consulta."""
    raiz = Path(landing)
    pais = pedido.pais
    pasta = f"pais={pais}"
    replay = pedido.acao == "replay"
    codigo = pedido.origem if replay else captura_id
    validar_id(codigo)
    legado = codigo == "legado"
    if legado and not replay:
        raise ValueError("ID reservado para arquivos legados.")
    arquivo = raiz / "capturas" / pasta / f"{codigo}.json"
    if legado:
        arquivo = raiz / pasta / f"generation_{pedido.inicio}_{pedido.fim}.json"
    metadados = raiz / "metadados" / pasta
    manifesto = metadados / f"{codigo}.json"
    anterior = json.loads(manifesto.read_bytes()) if manifesto.exists() else None
    if anterior:
        if not replay and anterior["pedido"] != vars(pedido):
            raise ValueError("ID já utilizado com parâmetros diferentes.")
        inicio, fim = anterior["inicio"], anterior["fim"]
        # No replay por ID, o período efetivo pode variar entre os países.
        minimo = anterior["ultimo_ano"]
    else:
        if replay and not legado:
            raise ValueError("Replay exige uma captura com manifesto.")
        ultimo = ultimo_bronze
        if pedido.modo == "incremental":
            for caminho in metadados.glob("*.json"):
                m = json.loads(caminho.read_bytes())
                if m["modo"] in ("inicial", "incremental"):
                    ultimo = max(ultimo or 0, m["ultimo_ano"])
        inicio, fim = periodo(pedido, ultimo, datetime.now(timezone.utc).year)
        minimo = ultimo if pedido.modo == "incremental" else fim

    if replay or anterior or arquivo.exists():
        conteudo = arquivo.read_bytes()
    else:
        conteudo = consultar_ember(pais, inicio, fim, obter_chave())
    chaves, timestamp, ultimo_ano = validar(conteudo, pais, inicio, fim, minimo)
    info = dict(captura_id=codigo, pais=pais, inicio=inicio, fim=fim,
                arquivo_origem=str(arquivo), extraido_em=timestamp, ultimo_ano=ultimo_ano,
                registros=len(chaves), sha256=hashlib.sha256(conteudo).hexdigest())
    if anterior:
        if any(anterior[k] != v for k, v in info.items()):
            raise ValueError("Arquivo diverge do manifesto da captura.")
        return anterior, chaves
    info.update(modo=pedido.modo, pedido=vars(pedido))
    if not replay:
        gravar_exclusivo(arquivo, conteudo)
        gravar_exclusivo(manifesto, json.dumps(info, sort_keys=True).encode())
    return info, chaves
