"""Vila Dark Automatico - servidor. So biblioteca padrao.
Local: 127.0.0.1:4790 sem senha. Na nuvem (Railway define PORT): 0.0.0.0 e SENHA OBRIGATORIA (VILA_SENHA)."""
import hashlib, hmac, json, mimetypes, os, re, sys, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import comum, energia, lixeira, operario
from comum import (BASE, CANAIS, CORREIO, DADOS, DATA, MEM, agora, cfg, fila, ler, msg, salvar_cfg, salvar_vila,
                   slug, travar, videos, vila)

SENHA = os.environ.get("VILA_SENHA", "")
REMOTO = bool(os.environ.get("PORT")) or os.environ.get("VILA_REMOTO") == "1"
TOKEN = hmac.new(SENHA.encode(), b"vila-sessao", hashlib.sha256).hexdigest() if SENHA else ""
APP = BASE / "app"
PUBLICO = ("/saude", "/login", "/manifest.webmanifest", "/sw.js", "/icons/")
LOGIN = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Vila</title><body style="background:#080614;color:#0ff;font-family:monospace;display:grid;place-items:center;height:100vh;margin:0">
<form method=post action=/login style="border:2px solid #0ff;padding:28px;box-shadow:0 0 24px #0ff4;text-align:center">
<h2 style="color:#f0c;margin:0 0 16px">VILA</h2><input type=password name=senha autofocus placeholder=senha
style="background:#120a2a;color:#0ff;border:1px solid #f0c;padding:12px;font-size:18px;width:220px"><br><br>
<button style="background:#f0c;color:#000;border:0;padding:12px 28px;font-size:16px;font-weight:bold">ENTRAR</button>
<p style="color:#f66">__ERRO__</p></form>"""

def mascarar():
    return bool(cfg().get("modo_gravacao"))

# ---------- dados ----------
def casa_pub(cid, x, q):
    ts = [t for t in q if t["casa"] == cid]
    est = "aguardando" if any(t["estado"] == "aguardando_aprovacao" for t in ts) else \
          "trabalhando" if any(t["estado"] == "fazendo" for t in ts) else \
          "energia" if any(t["estado"] == "esperando_energia" for t in ts) else \
          "falhou" if any(t["estado"] == "falhou" for t in ts[-1:]) else "parada" if x["estado"] == "pausada" else "livre"
    g = mascarar()
    return {"id": cid, "nome": x["sigla"] if g else x["nome"], "sigla": x["sigla"], "estado": x["estado"],
            "automatico": x.get("automatico", False), "status": est, "nicho": "•••" if g else x.get("nicho", "")}

def estado():
    v = vila(); q = fila(); g = mascarar(); vs = videos()
    tit = lambda x: "•••" if g else (x or "(sem titulo)")
    aprov = []
    for t in q:
        if t["estado"] == "aguardando_aprovacao":
            r = t.get("relatorio") or {}
            vd = next((x for x in vs if x["id"] == t.get("video")), None)
            aprov.append({"id": t["id"], "casa": t["casa"], "papel": t["papel"],
                          "resumo": "•••" if g else r.get("resumo", ""), "pergunta": "•••" if g else r.get("pergunta", ""),
                          "titulo": tit(vd and vd["titulo"]), "parada": cfg()["paradas"].get(t["papel"], "")})
    ativas = [t for t in q if t["estado"] in ("fazendo", "fila", "esperando_energia", "aguardando_aprovacao")]
    return {"agora": agora(), "nome": cfg()["nome"], "gravacao": g,
            "casas": [casa_pub(c, x, q) for c, x in v["casas"].items()],
            "aprovacoes": aprov, "energia": energia.estado(),
            "operario": {"ligado": v.get("operario_ligado", True), "rodando": len(operario._rodando),
                         "simulado": operario.simulando()},
            "fila": [{"id": t["id"], "casa": t["casa"], "papel": t["papel"], "estado": t["estado"]} for t in ativas][-30:],
            "correio": [{"video": x["id"], "casa": v["casas"].get(x["casa"], {}).get("sigla" if g else "nome", x["casa"]), "casa_id": x["casa"], "titulo": tit(x["titulo"])} for x in vs if x["estado"] == "correio"],
            "diario": [{**m, "casa": v["casas"].get(m["casa"], {}).get("sigla", "-") if g else m["casa"], "texto": "•••" if g and m["tipo"] != "energia" else m["texto"]}
                       for m in ler(DADOS / "mensagens.json", [])[-25:]][::-1],
            "equipe": {k: {"nome": f["nome"], "emoji": f["emoji"], "cor": f["cor"], "predio": f["predio"], "descricao": f["descricao"]}
                       for k, f in operario.catalogo()["funcionarios"].items()}}

def arquivos_video(vd):
    out = []
    for pasta in (Path(vd["caminho"]) / "03-Postar", Path(vd["caminho"]) / "04-Material", Path(vd["correio"])):
        if pasta.exists():
            for f in sorted(pasta.iterdir()):
                if f.is_file():
                    rel = f.relative_to(DATA).as_posix()
                    k = f.suffix.lower()
                    out.append({"nome": f.name, "url": "/arquivo?c=" + urllib.parse.quote(rel),
                                "tipo": "video" if k in (".mp4", ".webm") else "imagem" if k in (".png", ".jpg", ".jpeg") else "texto"})
    return out

def casa_detalhe(cid):
    v = vila(); x = v["casas"].get(cid)
    if not x:
        return None
    g = mascarar(); q = fila()
    mem = {}
    for n in ("CANAL", "ESTILO", "HISTORICO", "LICOES"):
        p = MEM / cid / f"{n}.txt"
        mem[n] = "•••" if g else (p.read_text(encoding="utf-8")[-3000:] if p.exists() else "")
    vids = [{"id": y["id"], "label": "video " + y["id"].split("-")[-1], "titulo": "•••" if g else y["titulo"], "estado": y["estado"], "arquivos": arquivos_video(y)}
            for y in videos() if y["casa"] == cid][::-1]
    return {**casa_pub(cid, x, q), "videos": vids, "memoria": mem,
            "tarefas": [{"id": t["id"], "papel": t["papel"], "estado": t["estado"], "custo": t["custo_usd"]}
                        for t in q if t["casa"] == cid][-15:][::-1]}

def preview(tid):
    t = comum.tarefa(tid)
    if not t or mascarar():
        return {"texto": "(oculto no modo gravacao)"}
    vd = next((x for x in videos() if x["id"] == t.get("video")), None)
    if not vd:
        return {"texto": ""}
    alvo = {"pauteiro": "01-Roteiro/tema.md", "roteirista": "01-Roteiro/roteiro.txt", "designer": "03-Postar/capa_texto.txt",
            "auditor": "03-Postar/descricao.txt", "narrador": "02-Audio/narracao.txt"}.get(t["papel"])
    p = Path(vd["caminho"]) / alvo if alvo else None
    return {"texto": p.read_text(encoding="utf-8")[:4000] if p and p.exists() else ""}

# ---------- casas ----------
def criar_casa(d):
    nome = (d.get("nome") or "").strip()[:40]
    if not nome:
        raise ValueError("nome vazio")
    with travar():
        v = vila(); cid = slug(nome); base = cid; n = 2
        while cid in v["casas"]:
            cid = f"{base}-{n}"; n += 1
        sigla = (d.get("sigla") or "".join(w[0] for w in nome.split())[:3] or nome[:2]).upper()[:4]
        v["casas"][cid] = {"nome": nome, "sigla": sigla, "nicho": (d.get("nicho") or "")[:80], "idioma": d.get("idioma", "pt-BR"),
                           "estado": "ativa", "automatico": bool(d.get("automatico", True)), "aprova_tema": True,
                           "voz_aprovada": False, "criada": agora()}
        salvar_vila(v)
    (CANAIS / cid).mkdir(parents=True, exist_ok=True); (CORREIO / cid).mkdir(parents=True, exist_ok=True)
    (MEM / cid).mkdir(parents=True, exist_ok=True)
    for f in ("CANAL", "PUBLICO", "ESTILO", "HISTORICO", "LICOES"):
        p = MEM / cid / f"{f}.txt"
        if not p.exists():
            p.write_text({"CANAL": f"Canal: {nome}\nNicho: {d.get('nicho', '')}\n"}.get(f, ""), encoding="utf-8")
    msg(cid, "Casa criada.", "ok")
    return cid

def apagar_casa(cid, confirmar):
    v = vila(); x = v["casas"].get(cid)
    if not x or confirmar != x["nome"]:
        raise ValueError("digite o nome exato da casa para apagar")
    for p in (CANAIS / cid, MEM / cid, CORREIO / cid):
        lixeira.enviar(p)
    with travar():
        v["casas"].pop(cid); salvar_vila(v)
        comum.gravar(DADOS / "fila.json", [t for t in fila() if t["casa"] != cid])
        comum.salvar_videos([y for y in videos() if y["casa"] != cid])

def postei(vid):
    with travar():
        vs = videos(); x = next((y for y in vs if y["id"] == vid), None)
        if not x or x["estado"] != "correio":
            raise ValueError("video nao esta no Correio")
        x["estado"] = "postado"; comum.salvar_videos(vs)
    lixeira.enviar(Path(x["caminho"]) / "04-Material")
    with open(MEM / x["casa"] / "HISTORICO.txt", "a", encoding="utf-8") as f:
        f.write(f"{agora()[:10]} postado {x['id']}\n")
    msg(x["casa"], "Video postado. Material pesado foi para a Lixeira.", "ok")

# ---------- HTTP ----------
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass

    def _json(self, obj, code=200, extra=None):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)

    def _html(self, txt, code=200, extra=None):
        b = txt.encode(); self.send_response(code); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)

    def _autenticado(self):
        if not SENHA:
            return True
        ck = self.headers.get("Cookie", "")
        m = re.search(r"vila_sessao=([0-9a-f]+)", ck)
        return bool(m) and hmac.compare_digest(m.group(1), TOKEN)

    def _liberar(self, path):
        return path == "/saude" or path == "/login" or any(path.startswith(p) for p in PUBLICO[2:])

    def _corpo(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 1_000_000:
            raise ValueError("corpo grande demais")
        raw = self.rfile.read(n) if n else b""
        return raw

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); path = u.path; qs = urllib.parse.parse_qs(u.query)
        try:
            if path == "/saude":
                return self._json({"ok": True})
            if path == "/login":
                return self._html(LOGIN.replace("__ERRO__", ""))
            if not self._liberar(path) and not self._autenticado():
                if path.startswith("/api/") or path == "/arquivo":
                    return self._json({"erro": "login"}, 401)
                self.send_response(302); self.send_header("Location", "/login"); self.send_header("Content-Length", "0"); self.end_headers(); return
            if path == "/api/estado":
                return self._json(estado())
            if path.startswith("/api/casa/"):
                d = casa_detalhe(path.split("/")[3])
                return self._json(d) if d else self._json({"erro": "casa nao existe"}, 404)
            if path == "/api/preview":
                return self._json(preview(qs.get("t", [""])[0]))
            if path == "/arquivo":
                return self._arquivo(qs.get("c", [""])[0])
            if path == "/logout":
                self.send_response(302); self.send_header("Set-Cookie", "vila_sessao=; Max-Age=0; Path=/")
                self.send_header("Location", "/login"); self.send_header("Content-Length", "0"); self.end_headers(); return
            return self._estatico(path)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            self._json({"erro": type(e).__name__}, 500)

    do_HEAD = do_GET

    def _estatico(self, path):
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        f = (APP / rel).resolve()
        if APP.resolve() not in f.parents or not f.is_file():
            return self._json({"erro": "nao encontrado"}, 404)
        b = f.read_bytes(); self.send_response(200)
        self.send_header("Content-Type", (mimetypes.guess_type(f.name)[0] or "application/octet-stream") +
                         ("; charset=utf-8" if f.suffix in (".html", ".css", ".js", ".webmanifest") else ""))
        self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-cache")
        self.end_headers(); self.wfile.write(b)

    def _arquivo(self, rel):
        f = (DATA / rel).resolve()
        if not any(r.resolve() in f.parents for r in (CANAIS, CORREIO)) or not f.is_file():
            return self._json({"erro": "nao encontrado"}, 404)
        tam = f.stat().st_size; ini, fim, code = 0, tam - 1, 200
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                ini = int(m.group(1)); fim = int(m.group(2)) if m.group(2) else fim
            else:
                ini = max(0, tam - int(m.group(2)))
            fim = min(fim, tam - 1); code = 206
        self.send_response(code); self.send_header("Content-Type", mimetypes.guess_type(f.name)[0] or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(fim - ini + 1))
        if code == 206:
            self.send_header("Content-Range", f"bytes {ini}-{fim}/{tam}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(f, "rb") as fh:
            fh.seek(ini); resto = fim - ini + 1
            while resto > 0:
                b = fh.read(min(65536, resto))
                if not b: break
                self.wfile.write(b); resto -= len(b)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        try:
            raw = self._corpo()
            if path == "/login":
                senha = urllib.parse.parse_qs(raw.decode()).get("senha", [""])[0]
                if SENHA and hmac.compare_digest(senha.encode(), SENHA.encode()):
                    seg = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
                    self.send_response(302); self.send_header("Set-Cookie", f"vila_sessao={TOKEN}; Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000{seg}")
                    self.send_header("Location", "/"); self.send_header("Content-Length", "0"); self.end_headers(); return
                time.sleep(1.5)
                return self._html(LOGIN.replace("__ERRO__", "senha errada"), 401)
            if not self._autenticado():
                return self._json({"erro": "login"}, 401)
            d = json.loads(raw or b"{}")
            cat = operario.catalogo()["funcionarios"]; v = vila()
            if path == "/api/tarefa":
                if d.get("casa") not in v["casas"] or d.get("papel") not in cat:
                    raise ValueError("casa ou papel invalido")
                t = comum.nova_tarefa(d["casa"], d["papel"], str(d.get("instrucao", ""))[:4000], video=d.get("video"))
                return self._json({"ok": True, "id": t["id"]})
            if path == "/api/aprovar":
                return self._json({"ok": operario.aprovar(d.get("tarefa"), str(d.get("comentario", ""))[:2000],
                                                          "ajuste" if d.get("decisao") == "ajuste" else "aprovar")})
            if path == "/api/recado":
                if d.get("casa") not in v["casas"]:
                    raise ValueError("casa invalida")
                t = comum.nova_tarefa(d["casa"], "auditor", "Recado da pessoa, distribua para quem deve fazer: " + str(d.get("texto", ""))[:2000])
                return self._json({"ok": True, "id": t["id"]})
            if path == "/api/video":
                if d.get("casa") not in v["casas"]:
                    raise ValueError("casa invalida")
                vid, t = operario.criar_video(d["casa"]); return self._json({"ok": True, "video": vid["id"]})
            if path == "/api/postei":
                postei(d.get("video")); return self._json({"ok": True})
            if path == "/api/operario":
                with travar():
                    v = vila(); v["operario_ligado"] = bool(d.get("ligado")); salvar_vila(v)
                return self._json({"ok": True})
            if path == "/api/gravacao":
                c = cfg(); c["modo_gravacao"] = bool(d.get("valor")); salvar_cfg(c); return self._json({"ok": True})
            if path == "/api/energia/calibrar":
                energia.calibrar(float(d["pct"])); return self._json({"ok": True, **energia.estado()})
            if path == "/api/casa":
                a = d.get("acao")
                if a == "criar":
                    return self._json({"ok": True, "id": criar_casa(d)})
                if d.get("id") not in v["casas"]:
                    raise ValueError("casa invalida")
                if a == "apagar":
                    apagar_casa(d["id"], d.get("confirmar", "")); return self._json({"ok": True})
                with travar():
                    v = vila(); x = v["casas"][d["id"]]
                    if a == "pausar": x["estado"] = "pausada"
                    elif a == "retomar": x["estado"] = "ativa"
                    elif a == "automatico": x["automatico"] = bool(d.get("valor"))
                    else: raise ValueError("acao invalida")
                    salvar_vila(v)
                return self._json({"ok": True})
            return self._json({"erro": "rota desconhecida"}, 404)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
            self._json({"erro": str(e) or type(e).__name__}, 400)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            self._json({"erro": type(e).__name__}, 500)

def semear():
    v = vila()
    if not v["casas"] and not v.get("semeado"):
        cid = criar_casa({"nome": "Teste", "sigla": "TST", "nicho": "casa ficticia para testes", "automatico": False})
        v = vila(); v["semeado"] = True; v.setdefault("operario_ligado", True); salvar_vila(v)

def main():
    comum.iniciar(); semear()
    if REMOTO and not SENHA:
        sys.exit("ERRO: na nuvem defina VILA_SENHA (o painel controla o seu Claude).")
    host = "0.0.0.0" if REMOTO else "127.0.0.1"
    port = int(os.environ.get("PORT") or cfg()["porta"])
    operario.iniciar()
    ThreadingHTTPServer.daemon_threads = True
    print(f"Vila em http://{host}:{port}  (senha: {'sim' if SENHA else 'nao'}, simulado: {operario.simulando()})", flush=True)
    ThreadingHTTPServer((host, port), H).serve_forever()

if __name__ == "__main__":
    main()
