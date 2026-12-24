"""Destino obrigatório por tarefa. Não há fallback para o catálogo da arquitetura anterior."""

import re


def destino(dbutils):
    for nome in ("ambiente", "catalogo"):
        dbutils.widgets.text(nome, "")
    ambiente = dbutils.widgets.get("ambiente")
    catalogo = dbutils.widgets.get("catalogo")
    if ambiente not in ("dev", "homolog"):
        raise ValueError("Target ausente ou inválido.")
    if not re.fullmatch(r"[a-z][a-z0-9_]*_" + ambiente, catalogo):
        raise ValueError(f"Catálogo inválido. Use um identificador isolado com sufixo _{ambiente}.")
    return catalogo
