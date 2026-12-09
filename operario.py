"""Operario: pega tarefas da fila e roda o funcionario certo (claude -p), com trava de energia.
Com "simular": true (ou VILA_SIMULAR=1) usa um Claude falso, so para testar o fluxo."""
import json, os, re, shutil, subprocess, threading, time
from datetime import datetime, timedelta
from pathlib import Path
import comum, energia, lixeira
from comum import (BASE, CANAIS, CORREIO, DADOS, MEM, agora, atualizar, cfg, fila, gravar, ler, msg,
                   nova_tarefa, salvar_videos, travar, videos, vila, salvar_vila)

RELAT = re.compile(r"=== RELATORIO VILA ===(.*?)=== FIM ===", re.S)
LIMITE = re.compile(r"usage limit|limit reached|rate limit|quota|credit balance|overloaded", re.I)
PERMISSOES = {"permissions": {"allow": ["Read", "Write", "Edit", "Glob", "Grep", "WebSearch", "WebFetch",
              "Bash(python:*)", "Bash(python3:*)", "Bash(ffmpeg:*)", "Bash(ffprobe:*)", "Bash(node:*)",
              "Bash(ls:*)", "Bash(mkdir:*)", "Bash(cp:*)", "Bash(mv:*)"]}}
_rodando = {}
_fim = threading.Event()

def catalogo():
    return ler(BASE / "funcionarios" / "catalogo.json", {"funcionarios": {}, "fluxo_video": []})

def simulando():
    return bool(cfg().get("simular")) or os.environ.get("VILA_SIMULAR") == "1"

# ---------- videos ----------
def video(vid):
    return next((v for v in videos() if v["id"] == vid), None)

def criar_video(casa):
    ym = datetime.now().strftime("%Y-%m")
    base = CANAIS / casa / ym; base.mkdir(parents=True, exist_ok=True)
    n = len([p for p in base.iterdir() if p.is_dir()]) + 1
    while (base / f"{n:02d}").exists():
        n += 1
    pv = base / f"{n:02d}"
    for sub in ("01-Roteiro", "02-Audio", "03-Postar", "04-Material"):
        (pv / sub).mkdir(parents=True)
    vid = {"id": f"{casa}-{ym}-{n:02d}", "casa": casa, "caminho": str(pv), "estado": "producao",
           "correio": str(CORREIO / casa / f"{ym}-{n:02d}"), "titulo": None, "criado": agora()}
    with travar():
        vs = videos(); vs.append(vid); salvar_videos(vs)
    t = nova_tarefa(casa, "pauteiro",
                    "Escolha o tema e o titulo do proximo video deste canal. Salve em 01-Roteiro/tema.md, "
                    "com a primeira linha exatamente assim: titulo: <titulo escolhido>", video=vid["id"])
    msg(casa, f"Novo video {vid['id']} na esteira.")
    return vid, t

# ---------- prompt ----------
def montar(t):
    c = vila()["casas"][t["casa"]]; v = video(t["video"]) if t.get("video") else None
    p = cfg()["paradas"]; papel = t["papel"]
    L = [t["instrucao"], "", f"Casa: {c['nome']} (id {t['casa']}). Nicho: {c.get('nicho') or 'a definir'}.",
         f"Pasta do canal (diretorio atual): {CANAIS / t['casa']}", f"Memoria da casa: {MEM / t['casa']}"]
    if v:
        L += [f"Pasta do video: {v['caminho']} (01-Roteiro, 02-Audio, 03-Postar, 04-Material)",
              f"Pasta do pacote final (Correio): {v['correio']}"]
        if v.get("titulo"):
            L.append(f"Titulo aprovado do video: {v['titulo']}")
    if papel == "roteirista":
        L.append("NAO pare para aprovacao do roteiro: termine com status: feito e proximo: narrador.")
    elif papel in p:
        L.append(f"Ao terminar, pare para aprovacao ({p[papel]}): status: aguardando_aprovacao.")
    fl = catalogo()["fluxo_video"]
    if papel in fl and papel != fl[-1]:
        L.append(f"proximo: {fl[fl.index(papel) + 1]}")
    return "\n".join(L)

def sistema(papel):
    f = BASE / "funcionarios"
    txt = (f / f"{papel}.md").read_text(encoding="utf-8") + "\n\n" + (f / "_regras_comuns.md").read_text(encoding="utf-8")
    arq = DADOS / "tmp" / f"sys-{papel}.md"; arq.write_text(txt, encoding="utf-8")
    return arq

# ---------- Claude real ----------
def rodar_claude(t, prompt):
    info = catalogo()["funcionarios"][t["papel"]]
    modelo = cfg()["modelos"][info["modelo"]]
    cwd = CANAIS / t["casa"]; cwd.mkdir(parents=True, exist_ok=True)
    (cwd / ".claude").mkdir(exist_ok=True)
    if not (cwd / ".claude" / "settings.json").exists():
        gravar(cwd / ".claude" / "settings.json", PERMISSOES)
    cmd = ["claude", "-p", prompt, "--append-system-prompt-file", str(sistema(t["papel"])), "--model", modelo,
           "--output-format", "stream-json", "--verbose", "--max-budget-usd", str(info["max_usd"])]
    flags = 0x08000000 if os.name == "nt" else 0
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", creationflags=flags)
    timer = threading.Timer(cfg()["tempo_max_tarefa_s"], p.kill); timer.start()
    texto, custo, bruto = "", 0.0, []
    try:
        for linha in p.stdout:
            bruto.append(linha)
            try:
                e = json.loads(linha)
            except Exception:
                continue
            if e.get("type") == "result":
                texto = e.get("result") or texto
                custo = float(e.get("total_cost_usd") or 0)
        p.wait()
    finally:
        timer.cancel()
    if not texto:
        texto = "".join(bruto)[-2000:]
    return texto, custo

# ---------- Claude falso (so para testar) ----------
def _mp4(dest):
    if shutil.which("ffmpeg"):
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=10",
                            "-t", "2", "-pix_fmt", "yuv420p", str(dest)])
        if r.returncode == 0:
            return
    dest.write_bytes(b"video simulado")

def _png(dest, texto):
    try:
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (640, 360), (12, 8, 30)); d = ImageDraw.Draw(im)
        d.rectangle([8, 8, 631, 351], outline=(0, 240, 255), width=4); d.text((30, 160), texto, fill=(255, 0, 200))
        im.save(dest)
    except Exception:
        dest.write_bytes(bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c6300010000050001"
                                       "0d0a2db40000000049454e44ae426082"))

def simular(t, v):
    time.sleep(0.4); papel = t["papel"]; pv = Path(v["caminho"]) if v else None
    fl = catalogo()["fluxo_video"]; prox = fl[fl.index(papel) + 1] if papel in fl and papel != fl[-1] else "nenhum"
    resumo = f"[simulado] {papel} concluiu."
    if papel == "pauteiro":
        (pv / "01-Roteiro" / "tema.md").write_text(f"titulo: Video de teste {v['id']}\nAngulo: simulado\n", encoding="utf-8")
    elif papel == "roteirista":
        (pv / "01-Roteiro" / "roteiro.txt").write_text("Roteiro simulado.\n", encoding="utf-8")
    elif papel == "narrador":
        (pv / "02-Audio" / "narracao.txt").write_text("audio simulado\n", encoding="utf-8")
    elif papel == "editor":
        _mp4(pv / "04-Material" / "video.mp4")
    elif papel == "designer":
        _png(pv / "03-Postar" / "capa.png", "CAPA TESTE"); (pv / "03-Postar" / "capa_texto.txt").write_text("TEXTO DA CAPA\n")
    elif papel == "auditor":
        for n, c in (("titulo.txt", v["titulo"] or "Teste"), ("descricao.txt", "Descricao simulada"), ("tags.txt", "teste,vila")):
            (pv / "03-Postar" / n).write_text(c, encoding="utf-8")
        shutil.copy(pv / "04-Material" / "video.mp4", pv / "03-Postar" / "video.mp4")
    elif papel == "carteiro":
        d = Path(v["correio"]); d.mkdir(parents=True, exist_ok=True)
        for f in (pv / "03-Postar").iterdir():
            shutil.copy(f, d / f.name)
        (d / "PACOTE.md").write_text(f"# Pacote {v['id']}\nPoste o video e a capa; depois clique em Postei.\n", encoding="utf-8")
    return (f"feito.\n=== RELATORIO VILA ===\nstatus: feito\nresumo: {resumo}\narquivos: \nproximo: {prox}\n"
            f"pergunta: \n=== FIM ===", 0.5)

# ---------- relatorio ----------
def ler_relatorio(texto):
    m = RELAT.findall(texto or "")
    if not m:
        return None
    rel = {}
    for linha in m[-1].strip().splitlines():
        if ":" in linha:
            k, _, val = linha.partition(":"); rel[k.strip().lower()] = val.strip()
    return rel

def aplicar(t, texto, custo):
    rel = ler_relatorio(texto); papel, casa = t["papel"], t["casa"]
    c = vila()["casas"][casa]; v = video(t["video"]) if t.get("video") else None
    if papel == "pauteiro" and v:
        tema = Path(v["caminho"]) / "01-Roteiro" / "tema.md"
        if tema.exists():
            m = re.search(r"^titulo:\s*(.+)$", tema.read_text(encoding="utf-8"), re.M | re.I)
            if m:
                with travar():
                    vs = videos()
                    for x in vs:
                        if x["id"] == v["id"]:
                            x["titulo"] = m.group(1).strip()
                    salvar_videos(vs)
    if rel is None:
        if LIMITE.search(texto or ""):
            return "esperando_energia", None
        msg(casa, f"{papel}: terminou sem o bloco RELATORIO VILA (parcial).", "alerta")
        return "falhou", {"status": "parcial", "resumo": "Sem relatorio no final.", "proximo": "nenhum"}
    status = rel.get("status", "parcial")
    p = cfg()["paradas"]
    precisa = papel in p and (papel != "pauteiro" or c.get("aprova_tema", True)) and \
        (papel != "narrador" or not c.get("voz_aprovada"))
    if status == "feito" and precisa:
        status = "aguardando_aprovacao"
    if papel == "roteirista" and status == "aguardando_aprovacao":
        status = "feito"
    if status == "parcial":
        status = "falhou"
    rel["status"] = status
    return {"feito": "feito", "aguardando_aprovacao": "aguardando_aprovacao"}.get(status, "falhou"), rel

def proxima(t, rel):
    fl = catalogo()["fluxo_video"]; prox = (rel or {}).get("proximo", "").strip().lower()
    if t["papel"] in fl and prox not in catalogo()["funcionarios"]:
        prox = fl[fl.index(t["papel"]) + 1] if t["papel"] != fl[-1] else ""
    return prox if prox in catalogo()["funcionarios"] else None

def concluir_etapa(t, rel, comentario=""):
    """Cria a proxima tarefa do fluxo; ao fim do carteiro, o video vai para o Correio."""
    if t["papel"] == "carteiro" and t.get("video"):
        with travar():
            vs = videos()
            for x in vs:
                if x["id"] == t["video"]:
                    x["estado"] = "correio"
            salvar_videos(vs)
        msg(t["casa"], "Pacote pronto no Correio. Poste e clique em Postei.", "ok")
    prox = proxima(t, rel)
    if prox:
        ins = f"Continue o video. Etapa anterior ({t['papel']}): {(rel or {}).get('resumo', '')}"
        if comentario:
            ins += f"\nComentario da pessoa: {comentario}"
        nova_tarefa(t["casa"], prox, ins, pai=t["id"], video=t.get("video"))

# ---------- execucao ----------
def executar(tid):
    try:
        t = comum.tarefa(tid); info = catalogo()["funcionarios"].get(t["papel"])
        if not info:
            atualizar(tid, estado="falhou", fim=agora()); return
        ok, motivo = energia.pode(info["max_usd"])
        if not ok:
            em = (datetime.now() + timedelta(minutes=cfg()["tentar_energia_min"])).isoformat(timespec="seconds")
            atualizar(tid, estado="esperando_energia", tentar_em=em)
            msg(t["casa"], f"Sem energia ({motivo}); tenta de novo as {em[11:16]}.", "energia"); return
        atualizar(tid, estado="fazendo", inicio=agora())
        v = video(t["video"]) if t.get("video") else None
        try:
            texto, custo = simular(t, v) if simulando() else rodar_claude(t, montar(t))
        except FileNotFoundError:
            msg(t["casa"], "Comando 'claude' nao encontrado no servidor.", "erro")
            atualizar(tid, estado="falhou", fim=agora()); return
        energia.registrar(t["casa"], t["papel"], custo)
        estado, rel = aplicar(t, texto, custo)
        if estado == "esperando_energia":
            em = (datetime.now() + timedelta(minutes=cfg()["tentar_energia_min"])).isoformat(timespec="seconds")
            atualizar(tid, estado=estado, tentar_em=em, custo_usd=custo)
            msg(t["casa"], "Limite da IA atingido; tenta de novo depois.", "energia"); return
        atualizar(tid, estado=estado, fim=agora(), custo_usd=custo, relatorio=rel)
        if estado == "feito":
            concluir_etapa(comum.tarefa(tid), rel)
            msg(t["casa"], f"{t['papel']}: {rel.get('resumo', 'feito')}", "ok")
        elif estado == "aguardando_aprovacao":
            msg(t["casa"], f"{t['papel']} aguarda a sua aprovacao.", "aprovacao")
        else:
            msg(t["casa"], f"{t['papel']} falhou: {(rel or {}).get('resumo', '')}", "erro")
    except Exception as e:                                   # nunca derruba a vila
        atualizar(tid, estado="falhou", fim=agora())
        msg("-", f"Erro interno no operario: {type(e).__name__}", "erro")
    finally:
        _rodando.pop(tid, None)

def aprovar(tid, comentario="", decisao="aprovar"):
    t = comum.tarefa(tid)
    if not t or t["estado"] != "aguardando_aprovacao":
        return False
    rel = t.get("relatorio") or {}
    if decisao == "ajuste":
        atualizar(tid, estado="feito")
        nova_tarefa(t["casa"], t["papel"], f"AJUSTE pedido pela pessoa: {comentario}\n\nTarefa original: {t['instrucao']}",
                    pai=tid, video=t.get("video"))
        return True
    if t["papel"] == "narrador":
        with travar():
            v = vila(); v["casas"][t["casa"]]["voz_aprovada"] = True; salvar_vila(v)
    atualizar(tid, estado="feito", aprovada=True)
    concluir_etapa(t, rel, comentario)
    msg(t["casa"], f"{t['papel']} aprovado.", "ok")
    return True

# ---------- laco ----------
def auto_videos():
    v = vila(); vs = videos(); q = fila()
    for cid, c in v["casas"].items():
        if c.get("estado") != "ativa" or not c.get("automatico"):
            continue
        if any(x["casa"] == cid and x["estado"] == "producao" for x in vs):
            continue
        if energia.pode(3.0)[0]:
            criar_video(cid)

def tick():
    q = fila(); agora_s = datetime.now().isoformat(timespec="seconds")
    for t in q:
        if t["estado"] == "esperando_energia" and t.get("tentar_em", "") <= agora_s:
            atualizar(t["id"], estado="fila")
    v = vila()
    if not v.get("operario_ligado", True):
        return
    auto_videos()
    q = fila()
    ocupadas = {t["casa"] for t in q if t["estado"] == "fazendo"}
    vagas = cfg()["vagas_operario"] - len(_rodando)
    for t in q:
        if vagas <= 0:
            break
        c = v["casas"].get(t["casa"])
        if t["estado"] != "fila" or t["casa"] in ocupadas or not c or c.get("estado") != "ativa" or t["id"] in _rodando:
            continue
        ocupadas.add(t["casa"]); vagas -= 1
        th = threading.Thread(target=executar, args=(t["id"],), daemon=True); _rodando[t["id"]] = th; th.start()

def iniciar():
    for t in fila():                                         # retoma o que ficou "fazendo"
        if t["estado"] == "fazendo":
            atualizar(t["id"], estado="fila")
    def laco():
        n = 0
        while not _fim.is_set():
            try:
                tick(); n += 1
                if n % 1800 == 0:
                    lixeira.esvaziar_antigos(30)
            except Exception as e:
                msg("-", f"Erro no laco do operario: {type(e).__name__}", "erro")
            _fim.wait(2)
    threading.Thread(target=laco, daemon=True).start()
