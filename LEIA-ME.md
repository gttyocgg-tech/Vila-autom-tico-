# Vila Dark Automático (versão Railway)

Painel cyberpunk que coordena funcionários Claude para produzir vídeos de canal dark.
Esta é uma **cópia adaptada**: o seu projeto original não foi alterado.

## Publicar no Railway (pelo celular)
1. Coloque estes arquivos no repositório do GitHub.
2. Railway → **New Project → Deploy from GitHub repo** → escolha o repositório.
3. No serviço: **Variables** → crie `VILA_SENHA` (uma senha forte) e `CLAUDE_CODE_OAUTH_TOKEN`
   (gere no computador com `claude setup-token`; ele usa a sua assinatura Max).
   Opcional: `ELEVENLABS_API_KEY`.
4. No serviço: **Volumes → Add Volume**, ponto de montagem `/data`. Sem isso tudo some a cada deploy.
5. **Settings → Networking → Generate Domain**. Abra o endereço, entre com a senha.
6. No Chrome do celular: ⋮ → **Instalar app** (ou "Adicionar à tela inicial").

## Rodar no computador (original, sem senha)
`Abrir Vila.bat` (Windows) ou `./abrir_vila.sh`. Fica só em 127.0.0.1:4790.

## Como funciona
Fluxo: pauteiro → roteirista → narrador → editor → designer → auditor → carteiro → Correio → "Postei".
Aprovações humanas: tema/título, voz nova, texto da capa, entrega final. O roteiro não para.
Energia: teto diário ~14,3% da semana, reserva 2%. Calibre na aba ⚡ digitando a % da tela de uso do Claude.
Modo gravação (👁): nomes viram sigla e títulos ficam ocultos.
Nada é apagado direto: vai para `dados/lixeira` (itens com mais de 30 dias são limpos).

## Teste
`python testar_fluxo.py` roda o fluxo completo com um Claude simulado e dados temporários.
Para ver o painel sem gastar nada: `VILA_SIMULAR=1 python vila.py`.

## Ainda não testado
O `claude` real dentro do Railway (login por token, FFmpeg, vozes, imagens). Os testes usaram Claude simulado.
