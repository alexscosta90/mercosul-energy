"""Contrato do snapshot Gold. Somente bytes verificados chegam ao DuckDB."""

import json
import re
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
ENERGY = "decimal(18,4)"
PCT = "decimal(10,4)"
COMMON = {"entity_code": "string", "entity": "string", "ano": "int"}
CONTRACT = {
    "matriz_eletrica": {
        "fonte": "string",
        "generation_twh": ENERGY,
        "share_of_generation_pct": PCT,
    },
    "balanco_eletrico": {
        "geracao_total_twh": ENERGY,
        "demanda_twh": ENERGY,
        "importacao_liquida_twh": ENERGY,
        "classificacao": "string",
    },
    "evolucao_renovaveis": {
        "renovaveis_twh": ENERGY,
        "fosseis_twh": ENERGY,
        "geracao_total_twh": ENERGY,
        "renovaveis_pct": PCT,
    },
}
for source in ("solar", "eolica"):
    CONTRACT["evolucao_" + source] = {
        source + "_twh": ENERGY,
        source + "_pct": PCT,
        source + "_ano_anterior_twh": ENERGY,
        source + "_base_2020_twh": ENERGY,
        source + "_base_2020_pct": PCT,
        "crescimento_twh": "decimal(20,4)",
        "crescimento_anual_pct": "decimal(26,2)",
        "indice_base_100": "decimal(25,2)",
        "crescimento_acumulado_pct": "decimal(26,2)",
        "evolucao_participacao_pp": "decimal(10,2)",
    }


def require(condition, label):
    if not condition:
        raise ValueError(label)


def read_files(folder):
    names = ["manifest.json", *(n + ".parquet" for n in CONTRACT)]
    checks = [line.split("  ") for line in (folder / "SHA256SUMS").read_text().splitlines()]
    require(len(checks) == len(names) and {n for _, n in checks} == set(names), "SHA256SUMS")
    files = {}
    for digest, name in checks:
        data = (folder / name).read_bytes()
        require(sha256(data).hexdigest() == digest, "SHA-256 de " + name)
        files[name] = data
    return files


def validate(files, version):
    m = json.loads(files["manifest.json"])
    require(
        m["source"] == "mercosul_energy_homolog.gold" and "v" + m["version"] == version,
        "origem ou versão",
    )
    require(datetime.fromisoformat(m["created_utc"]).tzinfo is not None, "data")
    require(set(m["tables"]) == set(CONTRACT), "tabelas")
    countries = m["countries"]
    require(
        countries
        and len(set(countries)) == len(countries)
        and all(re.fullmatch("[A-Z]{3}", c) for c in countries),
        "países",
    )
    start, end = m["period"]
    require(1000 <= start <= end <= 9999, "período")
    coverage = {(c, y) for c in countries for y in range(start, end + 1)}
    tables = {}
    for name, specific in CONTRACT.items():
        t = m["tables"][name]
        raw = files[name + ".parquet"]
        require(
            t["file"] == name + ".parquet"
            and t["bytes"] == len(raw)
            and sha256(raw).hexdigest() == t["sha256"],
            "manifesto " + name,
        )
        table = pq.read_table(pa.BufferReader(raw))
        fields = COMMON | specific
        require(table.column_names == list(fields) and len(t["columns"]) == len(fields), name)
        for i, (k, spec) in enumerate(fields.items()):
            field = table.schema.field(i)
            physical = {"string": "string", "int32": "int"}.get(
                str(field.type), str(field.type).replace("decimal128", "decimal").replace(" ", "")
            )
            require(
                physical == spec
                and t["columns"][i]
                == {"name": k, "type": spec, "nullable": field.nullable, "position": i},
                "schema " + k,
            )
        require(t["nulls"] == {k: table[k].null_count for k in fields}, "nulos " + name)
        keys = ["entity_code", "ano"] + (["fonte"] if name == "matriz_eletrica" else [])
        grain = list(zip(*(table[k].to_pylist() for k in keys)))
        require(
            t["key"] == keys
            and len(set(grain)) == table.num_rows == t["rows"]
            and all(None not in k for k in grain),
            "chaves " + name,
        )
        require({k[:2] for k in grain} == coverage, "cobertura " + name)
        tables[name] = table
    require(sum(x.num_rows for x in tables.values()) == m["rows"], "total")
    return m, tables
