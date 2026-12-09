"""Teste de ponta a ponta com Claude simulado e dados temporarios (nao toca na sua vila)."""
import json, os, subprocess, sys, tempfile, time, urllib.request, urllib.parse, http.cookiejar, shutil
tmp = tempfile.mkdtemp(); porta = "4799"
env = {**os.environ, "VILA_DADOS": tmp, "VILA_SIMULAR": "1", "VILA_SENHA": "segredo", "PORT": porta}
srv = subprocess.Popen([sys.executable, "vila.py"], env=env, cwd=os.path.dirname(os.path.abspath(__file__)))
cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
U = f"http://127.0.0.1:{porta}"
def req(m, p, d=None, abrir=op):
    r = urllib.request.Request(U + p, method=m, data=(json.dumps(d).encode() if d is not None else None), headers={"Content-Type": "application/json"})
    try:
        x = abrir.open(r); b = x.read()
        try: return x.status, json.loads(b)
        except Exception: return x.status, b
    except urllib.error.HTTPError as e:
        return e.code, e.read()
def ok(c, t):
    print(("OK   " if c else "FALHA"), t)
    if not c: raise SystemExit(1)
try:
    for _ in range(40):
        try: urllib.request.urlopen(U + "/saude"); break
        except Exception: time.sleep(0.25)
    ok(req("GET", "/api/estado", abrir=urllib.request.build_opener())[0] == 401, "sem login = 401")
    c, _ = req("POST", "/login", abrir=urllib.request.build_opener()); 
    ok(len(cj) == 0, "nada de cookie sem senha")
    data = urllib.parse.urlencode({"senha": "errada"}).encode()
    try: op.open(urllib.request.Request(U + "/login", data=data)); ok(False, "senha errada deveria falhar")
    except urllib.error.HTTPError as e: ok(e.code == 401, "senha errada = 401")
    op.open(urllib.request.Request(U + "/login", data=urllib.parse.urlencode({"senha": "segredo"}).encode()))
    ok(len(cj) == 1, "login com senha certa")
    c, e = req("GET", "/api/estado"); ok(c == 200 and e["casas"][0]["id"] == "teste", "casa Teste existe")
    ok(e["gravacao"] and e["casas"][0]["nome"] == "TST", "modo gravacao mostra sigla")
    c, r = req("POST", "/api/video", {"casa": "teste"}); ok(c == 200, "novo video")
    vid = r["video"]; aprovados = []
    for _ in range(120):
        time.sleep(0.5); c, e = req("GET", "/api/estado")
        for a in e["aprovacoes"]:
            req("POST", "/api/aprovar", {"tarefa": a["id"], "comentario": "ok"}); aprovados.append(a["papel"])
        if e["correio"]: break
    ok(aprovados == ["pauteiro", "narrador", "designer", "auditor"], f"4 aprovacoes na ordem certa: {aprovados}")
    ok(len(e["correio"]) == 1, "video chegou no Correio")
    req("POST", "/api/gravacao", {"valor": False}); c, d = req("GET", "/api/casa/teste")
    arqs = [a["nome"] for a in d["videos"][0]["arquivos"]]
    ok("PACOTE.md" in arqs and "video.mp4" in arqs and "capa.png" in arqs, f"pacote completo: {sorted(set(arqs))}")
    ok(d["videos"][0]["titulo"].startswith("Video de teste"), "titulo lido do tema.md")
    url = [a["url"] for a in d["videos"][0]["arquivos"] if a["nome"] == "video.mp4"][0]
    r2 = urllib.request.Request(U + url, headers={"Range": "bytes=0-9"})
    x = op.open(r2); ok(x.status == 206 and len(x.read()) == 10, "arquivo com Range (TV do celular)")
    ok(req("GET", "/arquivo?c=../../etc/passwd")[0] == 404, "bloqueia caminho fora das pastas")
    c, e = req("GET", "/api/estado"); ok(e["energia"]["semana_pct"] > 0, f"energia contou {e['energia']['semana_pct']}%")
    req("POST", "/api/energia/calibrar", {"pct": 40}); c, e = req("GET", "/api/estado"); ok(abs(e["energia"]["semana_pct"] - 40) < 0.1, "calibrar energia")
    ok(req("POST", "/api/postei", {"video": vid})[0] == 200, "Postei")
    ok(os.path.isdir(os.path.join(tmp, "dados", "lixeira")), "04-Material foi para a Lixeira")
    # trava de energia
    req("POST", "/api/energia/calibrar", {"pct": 99}); req("POST", "/api/tarefa", {"casa": "teste", "papel": "viabilidade", "instrucao": "x"})
    time.sleep(3.5); c, e = req("GET", "/api/estado")
    ok(any(f["estado"] == "esperando_energia" for f in e["fila"]), "trava de energia segura a tarefa")
    # casa nova + apagar
    c, r = req("POST", "/api/casa", {"acao": "criar", "nome": "Canal Dois", "nicho": "x"}); ok(c == 200, "criar casa")
    ok(req("POST", "/api/casa", {"acao": "apagar", "id": r["id"], "confirmar": "errado"})[0] == 400, "apagar exige o nome")
    ok(req("POST", "/api/casa", {"acao": "apagar", "id": r["id"], "confirmar": "Canal Dois"})[0] == 200, "apagar vai para a Lixeira")
    print("\nTUDO CERTO")
finally:
    srv.terminate(); shutil.rmtree(tmp, ignore_errors=True)
