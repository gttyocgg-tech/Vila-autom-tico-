"""Base compartilhada: pastas, JSON com trava, fila, mensagens, config.
Tudo que muda fica em DATA (no Railway: o volume, via VILA_DADOS=/data)."""
import json, os, re, shutil, threading, time, contextlib
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("VILA_DADOS") or BASE)
DADOS, MEM, CANAIS, CORREIO, REL = (DATA / n for n in ("dados", "memoria", "canais", "correio", "relatorios"))
LIXEIRA = DADOS / "lixeira"
_trava = threading.RLock()

def iniciar():
    for p in (DADOS, MEM, CANAIS, CORREIO, REL, DADOS / "tarefas", DADOS / "tmp"):
        p.mkdir(parents=True, exist_ok=True)
    if not (DATA / "config.json").exists():
        shutil.copy(BASE / "config.json", DATA / "config.json")

@contextlib.contextmanager
def travar():
    with _trava:
        yield

def ler(caminho, padrao):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except Exception:
        return padrao

def gravar(caminho, obj):
    p = Path(caminho); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)

def cfg():
    padrao = ler(BASE / "config.json", {})
    padrao.update(ler(DATA / "config.json", {}))
    return padrao

def salvar_cfg(c):
    gravar(DATA / "config.json", c)

def agora():
    return datetime.now().astimezone().isoformat(timespec="seconds")

# ---- estado da vila ----
def vila():
    return ler(DADOS / "vila.json", {"casas": {}})

def salvar_vila(v):
    gravar(DADOS / "vila.json", v)

def videos():
    return ler(DADOS / "videos.json", [])

def salvar_videos(v):
    gravar(DADOS / "videos.json", v)

# ---- fila ----
def fila():
    return ler(DADOS / "fila.json", [])

def nova_tarefa(casa, papel, instrucao, pai=None, video=None):
    with travar():
        q = fila()
        hoje = datetime.now().strftime("%Y%m%d")
        n = sum(1 for t in q if t["id"].startswith(f"T-{hoje}")) + 1
        t = {"id": f"T-{hoje}-{n:04d}", "casa": casa, "papel": papel, "instrucao": instrucao,
             "estado": "fila", "criada": agora(), "inicio": None, "fim": None,
             "custo_usd": 0, "relatorio": None, "pai": pai, "video": video}
        q.append(t); gravar(DADOS / "fila.json", q)
        return t

def atualizar(tid, **kw):
    with travar():
        q = fila()
        for t in q:
            if t["id"] == tid:
                t.update(kw); gravar(DADOS / "fila.json", q); return t
    return None

def tarefa(tid):
    return next((t for t in fila() if t["id"] == tid), None)

# ---- diario ----
def msg(casa, texto, tipo="info"):
    with travar():
        m = ler(DADOS / "mensagens.json", [])
        m.append({"quando": agora(), "casa": casa, "tipo": tipo, "texto": texto})
        gravar(DADOS / "mensagens.json", m[-300:])

def slug(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s.lower().strip()); return s.strip("-") or "casa"
