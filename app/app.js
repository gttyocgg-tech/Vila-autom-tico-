const $=s=>document.querySelector(s);
const e=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let E=null,aba="cidade",casaId=null,casaAba="esteira",D=null,vistos={};
const api=async(p,d)=>{const r=await fetch(p,d===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(d)});
 if(r.status===401){location="/login";throw 0}return r.json()};
const COR={trabalhando:"#00f0ff",aguardando:"#ffb300",falhou:"#ff4466",energia:"#ff00c8",livre:"#4a3f7a",parada:"#2a2450"};
const ABAS=[["cidade","🏙","Cidade"],["correio","📬","Correio"],["energia","⚡","Energia"],["diario","📜","Diário"],["oficina","🛠","Oficina"]];
const PRED=[["energia","Torre","#ffb300",30,"energia"],["ideias","Radar","#00f0ff",130,"cidade"],["prefeitura","Prefeit.","#38ff9c",230,"diario"],
 ["oficina","Oficina","#ff00c8",330,"oficina"],["correio","Correio","#ff7a00",430,"correio"],["arquivo","Arquivo","#8a7cff",530,"cidade"],["central","Central","#ff4466",630,"cidade"]];
async function atualizar(){
 try{E=await api("/api/estado")}catch(x){return}
 $("#nome").textContent=E.gravacao?"VILA":E.nome.toUpperCase();
 $("#bGrav").className=E.gravacao?"on":"";$("#bGrav").title=E.gravacao?"Gravação ligada":"Gravação desligada";
 const o=E.operario;$("#bOp").textContent=(o.ligado?"▶ AUTO":"⏸ PARADO")+(o.simulado?" (sim)":"");$("#bOp").className=o.ligado?"on":"pe";
 const en=E.energia;$("#barraI").style.width=Math.min(100,en.semana_pct)+"%";
 $("#barraT").textContent=`semana ${en.semana_pct}% · hoje ${en.hoje_pct}/${en.teto_dia_pct}%`;
 desenharCaixa();desenharMapa();desenharAbas();desenharPainel();
 if(casaId&&!$("#gaveta").hidden)abrirCasa(casaId,true);
}
function mudou(k,v){const s=JSON.stringify(v);if(vistos[k]===s)return false;vistos[k]=s;return true}
function desenharCaixa(){
 if(!mudou("cx",E.aprovacoes))return;const c=$("#caixa");
 c.innerHTML=E.aprovacoes.map(a=>`<div class="card am"><h3>⚠ Aprovar: ${e(a.parada||a.papel)} · ${e(E.casas.find(x=>x.id==a.casa)?.nome||a.casa)}</h3>
  <div>${e(a.titulo)}</div><div class="mut">${e(a.resumo)}</div>${a.pergunta?`<div class="mut">❓ ${e(a.pergunta)}</div>`:""}
  <button onclick="ver('${a.id}',this)">Ver conteúdo</button><div class="pre" id="pv-${a.id}" hidden></div>
  <textarea id="cm-${a.id}" rows="2" placeholder="Comentário (opcional)"></textarea>
  <div class="row"><button class="ok" onclick="aprovar('${a.id}','aprovar')">✔ Aprovar</button><button class="pe" onclick="aprovar('${a.id}','ajuste')">✎ Pedir ajuste</button></div></div>`).join("");
}
async function ver(id,b){const r=await api("/api/preview?t="+id);const p=$("#pv-"+id);p.textContent=r.texto||"(sem texto)";p.hidden=false}
async function aprovar(id,dec){const c=$("#cm-"+id).value;if(dec=="ajuste"&&!c){alert("Escreva o que ajustar.");return}
 await api("/api/aprovar",{tarefa:id,comentario:c,decisao:dec});vistos.cx=null;atualizar()}
function desenharMapa(){
 const k={c:E.casas.map(c=>c.id+c.status),p:E.aprovacoes.length,n:E.correio.length,en:E.energia.semana_pct};if(!mudou("mapa",k))return;
 let s=`<defs><filter id="g"><feGaussianBlur stdDeviation="2.2"/></filter></defs>`;
 for(let i=0;i<40;i++)s+=`<line class="chuva" x1="${(i*53)%720}" y1="${(i*37)%200-200}" x2="${(i*53)%720-4}" y2="${(i*37)%200-186}" stroke="#4a5fff55" style="animation-delay:-${(i%7)/5}s"/>`;
 PRED.forEach(([id,nome,cor,x,aba2],i)=>{const h=70+((i*37)%60),y=170-h;
  const luz=(id=="correio"&&E.correio.length)||(id=="prefeitura"&&E.aprovacoes.length)||(id=="central"&&E.operario.rodando);
  s+=`<g onclick="irAba('${aba2}')" style="cursor:pointer"><rect x="${x}" y="${y}" width="70" height="${h}" fill="#0d0a26" stroke="${cor}" stroke-width="2"/>
  <rect x="${x}" y="${y}" width="70" height="${h}" fill="none" stroke="${cor}" stroke-width="2" filter="url(#g)"/>`;
  for(let j=0;j<6;j++)s+=`<rect x="${x+10+(j%2)*28}" y="${y+14+Math.floor(j/2)*18}" width="14" height="8" fill="${cor}" opacity="${luz||(j+i)%3==0?.9:.25}" ${luz&&j==0?'class="pisca"':''}/>`;
  s+=`<text x="${x+35}" y="${y-6}" fill="${cor}" font-size="11" text-anchor="middle">${nome}</text></g>`});
 s+=`<rect x="0" y="170" width="720" height="6" fill="#ff00c8" opacity=".6"/>`;
 const n=Math.max(E.casas.length,1),w=Math.min(110,680/n);
 E.casas.forEach((c,i)=>{const x=20+i*(w+6),cor=COR[c.status]||"#4a3f7a";
  s+=`<g onclick="abrirCasa('${c.id}')" style="cursor:pointer"><rect x="${x}" y="200" width="${w}" height="70" fill="#100a2a" stroke="${cor}" stroke-width="2"/>
  <polygon points="${x-4},200 ${x+w/2},176 ${x+w+4},200" fill="#1a1040" stroke="${cor}" stroke-width="2"/>
  <rect x="${x+w/2-9}" y="${222}" width="18" height="48" fill="${cor}" opacity=".35" ${c.status=="aguardando"?'class="pisca"':''}/>
  <rect x="${x+8}" y="210" width="16" height="12" fill="${cor}" ${c.status=="trabalhando"?'class="pisca"':''}/>
  <text x="${x+w/2}" y="${290}" fill="${cor}" font-size="13" text-anchor="middle">${e(c.nome.slice(0,10))}</text></g>`});
 $("#mapa").innerHTML=s;
}
function desenharAbas(){if(!mudou("abas",[aba,E.correio.length]))return;
 $("#abas").innerHTML=ABAS.map(([k,i,n])=>`<button class="${aba==k?"on":""}" onclick="irAba('${k}')">${i}<br>${n}${k=="correio"&&E.correio.length?" ("+E.correio.length+")":""}</button>`).join("")}
function irAba(k){aba=k;vistos.painel=null;vistos.abas=null;atualizar()}
function desenharPainel(){
 const p=$("#painel");let h="";
 if(aba=="cidade"){h=E.casas.map(c=>`<div class="card" onclick="abrirCasa('${c.id}')"><h3>${e(c.nome)} <span class="tag s-${c.status}">${c.status}</span></h3>
  <span class="mut">${c.automatico?"automático":"manual"} · ${c.estado}</span></div>`).join("")||`<div class="card">Nenhuma casa. Vá em 🛠 Oficina.</div>`;
  h+=`<div class="card"><h3>Fila (${E.fila.length})</h3>${E.fila.map(t=>`<div class="mut">${e(t.papel)} · ${e(t.estado)}</div>`).join("")||"<span class=mut>vazia</span>"}</div>`}
 else if(aba=="correio"){h=E.correio.map(x=>`<div class="card"><h3>📦 ${e(x.titulo)}</h3><span class="mut">${e(x.casa)}</span><br><br>
  <button class="ok" onclick="postei('${x.video}')">Postei</button> <button onclick="abrirCasa('${x.casa_id}',false,'tv')">Ver arquivos</button></div>`).join("")||`<div class="card mut">Nada esperando para postar.</div>`}
 else if(aba=="energia"){const n=E.energia;h=`<div class="card"><h3>⚡ Energia</h3>Semana: <b>${n.semana_pct}%</b> · Hoje: <b>${n.hoje_pct}%</b> de ${n.teto_dia_pct}%<br>Reserva: ${n.reserva_pct}% · restante hoje: ${n.restante_hoje_pct}%
  <p class="mut">A Vila não lê o uso real. Digite a % que aparece na tela de uso do Claude para calibrar.</p>
  <input id="cal" type="number" step="0.1" placeholder="% usada na semana"><button class="ok" onclick="calibrar()">Calibrar</button></div>`}
 else if(aba=="diario"){h=E.diario.map(m=>`<div class="card"><span class="mut">${e(m.quando.slice(5,16).replace("T"," "))} · ${e(m.casa)}</span><br>${e(m.texto)}</div>`).join("")||`<div class="card mut">Sem mensagens.</div>`}
 else if(aba=="oficina"){h=`<div class="card"><h3>🛠 Nova casa (canal)</h3><input id="nc" placeholder="Nome do canal"><input id="ns" placeholder="Sigla (3 letras)" maxlength="4"><input id="nn" placeholder="Nicho">
  <button class="ok" onclick="criarCasa()">Criar casa</button></div><div class="card"><h3>Operário</h3><button onclick="op()">${E.operario.ligado?"Parar":"Ligar"} operário</button> <a href="/logout"><button class="pe">Sair</button></a></div>`}
 if(!mudou("painel",[aba,h]))return;
 const foco=document.activeElement?.id;p.innerHTML=h;
}
async function postei(v){await api("/api/postei",{video:v});atualizar()}
async function calibrar(){await api("/api/energia/calibrar",{pct:$("#cal").value});vistos.painel=null;atualizar()}
async function op(){await api("/api/operario",{ligado:!E.operario.ligado});atualizar()}
async function criarCasa(){const r=await api("/api/casa",{acao:"criar",nome:$("#nc").value,sigla:$("#ns").value,nicho:$("#nn").value});
 if(r.erro)alert(r.erro);else{irAba("cidade")}}
async function abrirCasa(id,silencio,aba2){
 casaId=id;if(aba2)casaAba=aba2;D=await api("/api/casa/"+id);const g=$("#gaveta");
 const ab=["esteira","tv","mural","equipe","memoria","recado","acoes"],nm={esteira:"Esteira",tv:"TV",mural:"Mural",equipe:"Equipe",memoria:"Memória",recado:"Recado",acoes:"Ações"};
 let h=`<div class="row"><button onclick="fechar()">← Voltar</button><h3 style="flex:3;margin:6px">${e(D.nome)} <span class="tag s-${D.status}">${D.status}</span></h3></div>
 <div class="row" style="overflow:auto">${ab.map(a=>`<button class="${casaAba==a?"on":""}" onclick="casaAba='${a}';abrirCasa('${id}')">${nm[a]}</button>`).join("")}</div>`;
 const arq=t=>D.videos.flatMap(v=>v.arquivos.filter(a=>a.tipo==t).map(a=>({...a,v})));
 if(casaAba=="esteira")h+=`<button class="ok" onclick="novoVideo()">+ Novo vídeo</button>`+D.videos.map(v=>`<div class="card"><h3>${e(v.titulo||"(sem título)")}</h3><span class="mut">${e(v.label)} · ${v.estado}</span></div>`).join("")+
  `<div class="card"><h3>Tarefas</h3>${D.tarefas.map(t=>`<div class="mut">${e(t.papel)} · ${e(t.estado)} · $${(t.custo||0).toFixed(2)}</div>`).join("")}</div>`;
 if(casaAba=="tv")h+=arq("video").map(a=>`<div class="card"><video controls playsinline preload="metadata" src="${a.url}"></video><div class="mut">${e(a.v.titulo||a.v.label)} · ${e(a.nome)}</div></div>`).join("")||`<div class="card mut">Nenhum vídeo ainda.</div>`;
 if(casaAba=="mural")h+=`<div class="grid">${arq("imagem").map(a=>`<img class="mu" src="${a.url}">`).join("")}</div>`||"";
 if(casaAba=="equipe")h+=Object.entries(E.equipe).map(([k,f])=>`<div class="card"><h3 style="color:${f.cor}">${f.emoji} ${e(f.nome)}</h3><span class="mut">${e(f.descricao)}</span><br>
  <button onclick="tarefa('${k}')">Dar tarefa</button></div>`).join("");
 if(casaAba=="memoria")h+=Object.entries(D.memoria).map(([k,t])=>`<div class="card"><h3>${k}</h3><div class="pre">${e(t||"(vazio)")}</div></div>`).join("");
 if(casaAba=="recado")h+=`<div class="card"><h3>Recado para a equipe</h3><textarea id="rec" rows="4"></textarea><button class="ok" onclick="recado()">Enviar</button></div>`;
 if(casaAba=="acoes")h+=`<div class="card"><button onclick="acao('${D.estado=="ativa"?"pausar":"retomar"}')">${D.estado=="ativa"?"Pausar casa":"Retomar casa"}</button>
  <button onclick="acao('automatico',${!D.automatico})">Automático: ${D.automatico?"ligado":"desligado"}</button></div>
  <div class="card"><h3>Apagar casa</h3><span class="mut">Vai para a Lixeira. Digite o nome exato (modo gravação desligado).</span><input id="apn" placeholder="nome da casa"><button class="pe" onclick="apagar()">Apagar</button></div>`;
 const sc=g.scrollTop,foco=document.activeElement;if(silencio&&foco&&["INPUT","TEXTAREA"].includes(foco.tagName))return;
 $("#gavetaC").innerHTML=h;g.hidden=false;g.scrollTop=sc;
}
function fechar(){$("#gaveta").hidden=true;casaId=null}
async function novoVideo(){await api("/api/video",{casa:casaId});atualizar()}
async function tarefa(papel){const i=prompt("O que esse funcionário deve fazer?");if(i)await api("/api/tarefa",{casa:casaId,papel,instrucao:i});atualizar()}
async function recado(){await api("/api/recado",{casa:casaId,texto:$("#rec").value});$("#rec").value="";atualizar()}
async function acao(a,v){await api("/api/casa",{acao:a,id:casaId,valor:v});abrirCasa(casaId)}
async function apagar(){const r=await api("/api/casa",{acao:"apagar",id:casaId,confirmar:$("#apn").value});if(r.erro)alert(r.erro);else{fechar();atualizar()}}
$("#bGrav").onclick=async()=>{await api("/api/gravacao",{valor:!E.gravacao});vistos={};atualizar()};
$("#bOp").onclick=op;
if("serviceWorker" in navigator)navigator.serviceWorker.register("sw.js").catch(()=>{});
atualizar();setInterval(atualizar,4000);
