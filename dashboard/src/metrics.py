from decimal import ROUND_HALF_UP, Decimal


def br(number, signed=False):
    if number is None:
        return "—"
    value = Decimal(str(number)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    prefix = "+" if signed and value > 0 else ""
    if not value:
        return ("−" if number < 0 else "") + "<0,01" if number else "0,00"
    return prefix + f"{value:,.2f}".translate(str.maketrans(",.-", ".,−"))


def delta(current, prev, pct=False):
    if current is None or prev is None or (not pct and not prev):
        return None
    diff = Decimal(str(current)) - Decimal(str(prev))
    return diff if pct else diff * 100 / Decimal(str(prev))


def insights(now, first, ranking, names):
    notes = []
    if len(ranking) > 1 and now["g"] > 0:
        leaders = [names[x["code"]] for x in ranking if x["g"] == ranking[0]["g"]]
        share = 100 * ranking[0]["g"] / now["g"]
        notes.append(
            (
                "Liderança",
                f"{' e '.join(leaders)} · {br(share)}% da geração elétrica por líder."
                if len(leaders) > 1
                else f"{leaders[0]} responde por {br(share)}% da geração elétrica selecionada.",
            )
        )
    if first and first["yr"] < now["yr"]:
        gain = now["g"] - first["g"]
        notes.append(
            (
                "Evolução",
                f"De {first['yr']} a {now['yr']}, a geração elétrica variou {br(gain, True)} TWh.",
            )
        )
    if now["d"] and now["d"] > 0 and now["net"] is not None:
        notes.append(
            (
                "Intercâmbio elétrico",
                f"{balance_class(now['net'])} · {br(abs(100 * now['net'] / now['d']))}% da demanda.",
            )
        )
    return notes


def total(values):
    values = list(values)
    return sum(values) if values and None not in values else None


def ratio(x, y):
    return x * Decimal(100) / y if x is not None and y else None


def diff(b, a):
    return b - a if b is not None and a is not None else None


def describe(x, unit="", signed=False):
    return f"{br(x, signed)} {unit}".strip() if x is not None else "—"


def extreme(values, highest=True):
    valid = {k: v for k, v in values.items() if v is not None}
    if not valid:
        return "Sem dados", None
    best = (max if highest else min)(valid.values())
    return " / ".join(k for k, v in valid.items() if v == best), best


def annual(data, countries, year):
    """Soma com cobertura fechada, sem completar volumes faltantes com zeros."""
    rows = [data.get((c, year), {}) for c in countries]
    values = {
        k: total(row.get(k) for row in rows) for k in ("g", "d", "net", "r", "f", "solar", "eolica")
    }
    if len(rows) == 1:
        values.update(rows[0])
    for key, pct in [("r", "rp"), ("solar", "solar_p"), ("eolica", "eolica_p")]:
        if len(rows) != 1 or not values["g"] or values[key] is None:
            values[pct] = ratio(values[key], values["g"])
        else:
            values.setdefault(pct, None)
    values["balance_pct"] = ratio(values["net"], values["d"])
    values["combined"] = total([values["solar"], values["eolica"]])
    values["combined_pct"] = ratio(values["combined"], values["g"])
    return values


EXCHANGE_GUIDE = (
    "Valores positivos indicam importação líquida e valores negativos indicam exportação líquida."
)


def balance_class(net):
    if net is None:
        return "Dados indisponíveis"
    if net == 0:
        return "Intercâmbio equilibrado"
    return "Importador líquido" if net > 0 else "Exportador líquido"


def exchange_text(value, unit):
    if value is None:
        return balance_class(None)
    return f"{balance_class(value)} · {describe(abs(value), unit)}"


BASE = 2020


def cagr(final, initial, years):
    if final is None or initial is None or initial <= 0 or final < 0 or years <= 0:
        return None
    return ((Decimal(final) / initial) ** (Decimal(1) / years) - 1) * 100


def proportional(data, countries, year, key):
    """A defasagem anual é cronológica e a base independe do filtro de tela."""
    now = annual(data, countries, year)
    base = annual(data, countries, BASE)
    previous = annual(data, countries, year - 1)
    x, b, p = now[key], base[key], previous[key]

    def share(row):
        if key == "g":
            return ratio(row["g"], row["g"])
        return row["rp" if key == "r" else key + "_p"]

    direct = len(countries) == 1 and key in ("solar", "eolica")

    def value(field, derived):
        return now.get(key + "_" + field) if direct else derived

    result = {
        "x": x,
        "base": b,
        "annual": value("annual", delta(x, p)) if p and x is not None else None,
        "index": None,
        "growth": None,
        "cagr": None,
        "pp": None,
    }
    if year >= BASE and x is not None and b is not None:
        if b > 0:
            result["index"] = value("index", ratio(x, b))
            result["growth"] = value("growth", delta(x, b))
            result["cagr"] = cagr(x, b, year - BASE)
        if share(now) is not None and share(base) is not None:
            result["pp"] = value("pp", diff(share(now), share(base)))
    return result
