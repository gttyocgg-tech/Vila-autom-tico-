"""Trava de energia. A vila NAO le o uso real da conta: voce calibra digitando a % da tela de uso,
e depois ela soma custo_usd / estimativa_semana_usd * 100 por tarefa."""
from datetime import datetime, timedelta, timezone
import comum

def _tz(nome):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(nome)
    except Exception:
        return timezone(timedelta(hours=-3))

def _agora():
    return datetime.now(_tz(comum.cfg()["energia"]["fuso"]))

def _inicio_semana(a):
    e = comum.cfg()["energia"]
    ini = a.replace(hour=e["reset_hora"], minute=0, second=0, microsecond=0)
    ini -= timedelta(days=(ini.weekday() - e["reset_dia"]) % 7)
    if ini > a:
        ini -= timedelta(days=7)
    return ini

def _dados():
    d = comum.ler(comum.DADOS / "energia.json", {"base_pct": 0.0, "semana": None, "livro": []})
    a = _agora(); ini = _inicio_semana(a).isoformat()
    if d["semana"] != ini:                       # virou a semana: zera
        d = {"base_pct": 0.0, "semana": ini, "livro": d["livro"][-500:]}
        comum.gravar(comum.DADOS / "energia.json", d)
    return d

def _pct(custo):
    return custo / comum.cfg()["energia"]["estimativa_semana_usd"] * 100

def estado():
    d = _dados(); e = comum.cfg()["energia"]; a = _agora()
    ini = d["semana"]
    sem = d["base_pct"] + sum(x["pct"] for x in d["livro"] if x["quando"] >= ini)
    hoje0 = a.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    hoje = sum(x["pct"] for x in d["livro"] if x["quando"] >= hoje0)
    return {"semana_pct": round(sem, 1), "hoje_pct": round(hoje, 1), "teto_dia_pct": e["teto_dia_pct"],
            "reserva_pct": e["reserva_pct"], "restante_hoje_pct": round(max(0, e["teto_dia_pct"] - hoje), 1),
            "semana_inicio": ini}

def pode(custo_teto_usd):
    s = estado(); add = _pct(custo_teto_usd); e = comum.cfg()["energia"]
    if s["hoje_pct"] + add > s["teto_dia_pct"]:
        return False, "teto do dia"
    if s["semana_pct"] + add > 100 - e["reserva_pct"]:
        return False, "reserva da semana"
    return True, ""

def registrar(casa, papel, custo_usd):
    with comum.travar():
        d = _dados()
        d["livro"].append({"quando": _agora().isoformat(timespec="seconds"), "casa": casa, "papel": papel,
                           "custo_usd": round(custo_usd, 4), "pct": round(_pct(custo_usd), 3)})
        comum.gravar(comum.DADOS / "energia.json", d)

def calibrar(pct):
    with comum.travar():
        d = _dados()
        soma = sum(x["pct"] for x in d["livro"] if x["quando"] >= d["semana"])
        d["base_pct"] = float(pct) - soma
        comum.gravar(comum.DADOS / "energia.json", d)
