<!-- Este é o README: a primeira coisa que aparece ao abrir o repositório. -->

<p><img src="assets/banner.svg" alt="Atlas, assistente de IA que roda no seu computador" width="100%"></p>

Assistente pessoal para Windows que conversa em português por texto ou voz, pesquisa na web, busca nos seus documentos e age no computador com a sua aprovação. Os modelos de IA rodam localmente com o [Ollama](https://ollama.com), sem API paga.

**Status:** fase 15 de 20, com 111 testes automatizados.

<!-- Captura do painel web. Para atualizar, troque o arquivo assets/painel.png -->
<p><img src="assets/painel.png" alt="Painel do Atlas com o anel de voz, as rotinas e a conversa" width="100%"></p>

## O que ele faz

<!-- Lista conferida com backend/tools/registry.py -->
| Área | Ferramentas | Pede aprovação? |
| --- | --- | --- |
| Sistema | ver a hora, listar arquivos | não |
| Documentos | buscar nos seus arquivos e notas | não |
| Notas | criar notas e acrescentar texto | sim |
| Web | pesquisar e consultar páginas | sim |
| Agenda (opcional) | consultar compromissos | não |
| Agenda (opcional) | preparar um compromisso novo | sim |
| GitHub (opcional) | consultar repositórios, pull requests, issues e commits | não |
| GitHub (opcional) | abrir uma issue | sim |
| Chrome (opcional) | listar as abas abertas | não |
| Chrome (opcional) | ler uma aba, abrir site ou pesquisa | sim |
| Arquivos (opcional) | procurar e ler nas pastas que você escolher | não |
| Arquivos (opcional) | abrir um arquivo na tela | sim |
| Visão | descrever o que está na tela | sim |
| Computador | abrir programas permitidos, clicar, digitar | sim |
| Casa (opcional) | ligar e desligar aparelhos do Home Assistant | sim |
| Código | ler arquivos, consultar o Git | não |
| Código | rodar os testes | sim |

Quem decide se uma ação precisa de aprovação é o código em `backend/core/security.py`, não o modelo de IA. No painel, o pedido aparece na tela com os detalhes antes de qualquer coisa acontecer.

## Tecnologias

- **Backend:** Python, FastAPI e SQLite
- **IA local:** Ollama (conversa, visão e busca em documentos), faster-whisper (fala para texto) e Piper (texto para fala)
- **Frontend:** React, TypeScript e Vite
- **Testes:** Pytest

## Organização

```text
backend/
  core/      agente, configuração, segurança e conexão com o modelo
  tools/     ferramentas que o agente pode usar
  rag/       busca em documentos com vetores locais
  memory/    histórico das conversas
  voice/     gravação, transcrição e fala
  api/       API com FastAPI, aprovações e relatórios
frontend/    painel em React e TypeScript
tests/       testes com Pytest
```

Os dados da instalação ficam em `data/` e a configuração fica em `.env`.

## Instalação no Windows

Use Git, Python 3.12, Node.js 24 e Ollama. Abra o PowerShell na raiz do repositório.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
ollama pull qwen3:4b-instruct
ollama pull moondream
ollama pull bge-m3
npm --prefix frontend ci
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
```

Abra [Atlas local](http://localhost:8000). Mude `AGENT_NAME` no `.env` para personalizar o nome. Use `ollama list` para verificar os modelos instalados e [o estado da API](http://localhost:8000/api/status) para verificar o nome e o modelo configurado. O estado da API indica que o backend iniciou. O primeiro pedido ao chat testa a conexão com o modelo.

Para desenvolvimento do painel, rode `npm --prefix frontend run dev` e abra [o servidor do frontend](http://localhost:5173). Para as ferramentas de navegação web, instale também o navegador com `.\.venv\Scripts\python.exe -m playwright install chromium`.

## Aplicativo desktop no Windows

Abra o Ollama e execute `.\InstalarAtlasDesktop.cmd` no PowerShell a partir da pasta do Atlas. O instalador baixa o modelo de conversa **Qwen3 4B Instruct**, o modelo de busca em documentos **bge-m3** (cerca de 1,2 GB) e a voz brasileira **Faber** do Piper, instala a janela desktop e gera a interface. Depois, dê dois cliques em **AbrirAtlas.cmd**. A janela usa o WebView2 do Windows e abre sem precisar de uma janela do navegador. Autorize o microfone quando o Windows ou a janela pedir.

Se o Atlas pedir o runtime, instale o [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). O comando de instalação seleciona o Qwen3 e a voz Faber para esta cópia do Atlas; os demais ajustes do `.env` e os dados locais são preservados.

Para abrir a janela ao entrar no Windows, execute `.\ConfigurarInicializacaoAtlas.cmd ativar-janela`. A opção de iniciar só o painel local segue abaixo.

### Se as respostas demorarem

Confira no `.env` se `OLLAMA_MODEL` é `qwen3:4b-instruct`. A variante `qwen3:4b` escreve um raciocínio longo, em geral em inglês, antes de cada resposta, mesmo quando o Atlas pede para não fazer isso. Para trocar, rode `ollama pull qwen3:4b-instruct`, ajuste o `.env` e reinicie o Atlas.

### Conversa por voz mais rápida

Para experimentar um modelo menor em conversas por voz, rode `ollama pull qwen3:1.7b` e marque **Voz rápida** no Painel. Desmarque para voltar ao modelo principal. O chat digitado continua usando o modelo principal.

Após falar, o painel mostra o tempo de transcrição, resposta e preparação do áudio. Quando o Ollama envia as métricas, o Atlas mostra também o tempo para carregar o modelo, ler o contexto e gerar o texto.

## Iniciar junto com o Windows

Depois de instalar as dependências e gerar o painel, execute uma vez na pasta do Atlas:

```powershell
.\ConfigurarInicializacaoAtlas.cmd
```

O atalho **Atlas** é adicionado à pasta de inicialização da sua conta, sem precisar de administrador. Ao entrar no Windows, o Atlas inicia em segundo plano. Abra [o painel local](http://localhost:8000) no navegador quando quiser usar. O servidor escuta apenas em `127.0.0.1`.

O chat e a visão usam o Ollama. O instalador oficial do Ollama para Windows registra sua própria inicialização com a sessão. Se você desativou essa opção, reative o Ollama em **Configurações → Aplicativos → Inicialização** para ter os modelos disponíveis ao entrar. Se o painel não abrir, confira `data/inicializacao.log` e se a porta 8000 está ocupada.

Para desativar a inicialização do Atlas:

```powershell
.\ConfigurarInicializacaoAtlas.cmd desativar
```

Esse comando remove o atalho de futuros logins. Se mudar a pasta do Atlas, execute a ativação novamente no novo local.

## Painel, rotinas e casa inteligente

A tela **Painel** reúne o anel de energia, a conversa e os tempos da voz. O anel reage ao volume do microfone e da resposta. As demais telas ficam no menu lateral, e **Conexões** mostra o que está funcionando.

Em **Rotinas**, comece de um modelo (Chegada em casa, Saindo de casa, Boa noite, Bom dia) ou crie a sua:

- **Frases:** a frase inteira precisa bater, com ou sem o nome do assistente. "Atlas, cheguei" dispara e "cheguei a pensar que…" segue para o chat. O reconhecimento da frase não usa o modelo de IA.
- **Início automático:** ao abrir o Atlas ou em um horário, nos dias escolhidos. A janela precisa estar aberta. Um horário que passou há mais de 10 minutos é pulado.
- **Passos:** falar, fazer um pedido ao Atlas, abrir um programa permitido, esperar e ligar ou desligar um aparelho. Abrir programas e outras ações sensíveis continuam pedindo aprovação. Um passo que falha é registrado na conversa e os seguintes continuam. Uma recusa encerra a rotina.

A tela **Aparelhos** é opcional. Ela controla luzes, tomadas, interruptores e ventiladores por um [Home Assistant](https://www.home-assistant.io/) da sua rede, com o endereço e um token de acesso de longa duração. O token fica sem criptografia em `data/memory.db`, só neste computador. Rotinas e cliques na tela acionam o aparelho na hora. Pedidos em linguagem natural pelo chat passam pela sua aprovação.

### Chamar pelo nome, sem clicar

No **Painel**, marque **Atender quando eu disser "Atlas"** e autorize o microfone. O Atlas lembra da escolha.

- Fale tudo de uma vez ("Atlas, que horas são?") ou diga só "Atlas", espere o sinal sonoro e faça o pedido em até 8 segundos. O nome precisa vir no início da frase.
- Com a opção ligada, o microfone fica aberto. Cada frase é transcrita pelo Whisper neste computador para procurar o nome. O que não começa com o nome é descartado, sem ser salvo nem mostrado. Isso usa o processador sempre que alguém fala por perto.
- Enquanto o Atlas pensa, fala ou espera uma aprovação, ele não escuta. Falas contínuas de mais de 15 segundos, como TV e música, são ignoradas, e com esse som ao fundo ele pode não perceber o nome.

## Agenda, GitHub, Chrome e arquivos

Na tela **Conexões**, clique em **Adicionar** no serviço e siga os passos. Cada um é opcional e pode ser desligado em **Desconectar**.

- **Agenda:** cole o endereço secreto no formato iCal do Google Agenda. "O que tenho na agenda amanhã?" consulta os compromissos. "Marque dentista amanhã às 15h" abre a tela do Google Agenda preenchida, e o compromisso só é criado quando você clica em **Salvar**. A consulta aceita outras agendas com endereço iCal. A criação usa sempre o Google Agenda.
- **GitHub:** crie um token pelo link da tela, que já traz as permissões. O Atlas consulta os repositórios que o token alcança e só abre issues com a sua aprovação.
- **Chrome:** exige o Chrome 144 ou mais novo. Digite `chrome://inspect/#remote-debugging` na barra de endereço, marque a opção e clique em **Conectar** no Atlas. O Chrome pergunta se você permite a cada vez que o Atlas ou o Chrome é reaberto. O Atlas não clica nem preenche formulários nas páginas. Se ele não souber qual aba ler, diga parte do título.
- **Arquivos:** escolha as pastas, como Documentos e Downloads. O Atlas lê PDF, Word (`.docx`), texto e CSV, e abre também planilhas, apresentações, imagens, áudio e vídeo no programa padrão. Programas e scripts ficam de fora. Arquivos longos são lidos só no começo.

**Privacidade:** o que o Atlas lê é processado pelo modelo local. O endereço da agenda e o token do GitHub ficam sem criptografia em `data/memory.db`, só neste computador. A opção do Chrome dá controle total do navegador a qualquer programa que você permitir, então recuse a pergunta do Chrome quando você não tiver pedido nada ao Atlas. Desmarque a opção no Chrome para encerrar esse acesso. Para perfis em outra pasta, use `CHROME_USER_DATA` no `.env`.

## Web e arquivos

Na tela **Web e notas**, cole o endereço HTTPS de uma página pública ou prepare uma nota. O Atlas mostra o endereço antes da consulta e, para uma gravação, mostra a operação, o caminho completo e o texto a salvar. A recusa encerra a ação. Esses controles funcionam com o backend ligado, mesmo com o Ollama desligado. Você também pode solicitar as ações em linguagem natural pelo chat.

- A pesquisa na web pelo chat mostra o termo no painel e só o envia depois da sua aprovação.
- Configure `WEB_HOSTS` no `.env` com uma lista de domínios públicos confiáveis separados por vírgula. A consulta extrai texto e informa a fonte. Sites privados, páginas que exigem login e páginas dependentes de JavaScript podem precisar de uma integração própria.
- Use `NOTES_DIRECTORY` no `.env` para escolher a pasta de notas. O padrão é `data/notas`. O Atlas pode criar arquivos `.txt` ou `.md` e acrescentar texto aos que já existem nessa pasta. Criar uma nota com nome já existente preserva o arquivo.
- Em Windows, o chat também pode pedir autorização para abrir aplicativos permitidos, clicar e digitar. Revise a ação no painel antes de aprová-la.

Relatórios de Git e pytest são uma ferramenta opcional. Para habilitá-la, cadastre projetos confiáveis em `data/projects.json` no formato `{"Projeto de exemplo":{"path":"C:/Projetos/Exemplo"}}`. O campo opcional `python` aponta para o interpretador do projeto. O pytest roda na raiz cadastrada após aprovação.

## Perguntar sobre seus documentos

Coloque arquivos `.pdf`, `.txt`, `.md` ou `.csv` em `data/documentos`, clique em **Atualizar documentos** na tela **Documentos** e pergunte, por exemplo, "procure nos meus documentos quando é a reunião semanal". As notas do Atlas também entram na busca. Se o Atlas já estava instalado, rode antes `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` e `ollama pull bge-m3`.

- Clique em **Atualizar documentos** sempre que incluir, alterar ou apagar um arquivo. Só os arquivos novos ou alterados são processados de novo, e os apagados saem da busca.
- Tudo roda no seu computador. Os vetores ficam em `data/knowledge.db`, separado do histórico de conversas em `data/memory.db`.
- Use `DOCUMENTS_DIRECTORY` no `.env` para escolher outra pasta. No terminal, `python -m backend.rag.ingest` faz a mesma atualização e `python -m backend.rag.ingest <arquivo ou pasta>` inclui um caminho avulso.
- Cite "meus documentos" ou "minhas anotações" na pergunta. Sem isso, o modelo pode responder com conhecimento geral em vez de consultar a base.
- PDFs escaneados, que são só imagem, precisam de OCR e aparecem como "sem texto extraível".

## Microfone, voz e janela

- Clique em **Falar com o Atlas** e faça uma pergunta. Depois de uma pausa na fala (ou ao clicar em **Enviar fala**), o Atlas transcreve, envia o pedido e responde por voz. Clique em **Falar com o Atlas** novamente para outro turno. **Cancelar** descarta a gravação. A primeira transcrição pode baixar o modelo Whisper `small`, que roda localmente.
- A síntese usa o modelo neural pt-BR do Piper. Instale a voz pela configuração desktop para obter áudio também no painel web. A resposta sempre fica visível no chat.
- Use **Parar voz** para interromper a leitura. **Ler também respostas digitadas** ativa a voz para pedidos de texto. As ações que exigem autorização continuam aguardando sua decisão no painel.
- Escolha **Ler janela ou aba**, selecione uma janela ou aba no navegador e deixe o Ollama analisar a captura. Se quiser fazer uma pergunta específica, escreva-a antes de clicar. A captura é pontual e a sessão de compartilhamento é encerrada logo depois.
- Os modos de terminal continuam disponíveis com `python -m backend.main` e `python -m backend.voice_main`, usando o Python do ambiente virtual.

## Validação

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm --prefix frontend run lint
npm --prefix frontend run build
```

No Windows, confira chat com o Ollama ligado e desligado, aprovação e recusa de uma ferramenta, relatório com Git e sem Git, reabertura do histórico e retorno dos testes. Em Edge ou Chrome, valide permissão e cancelamento do microfone, transcrição em português, interrupção da voz e captura de uma janela. App externo, foco e digitação precisam ser conferidos na sessão gráfica real.

## Voltar à Fase 14

A referência [backup/atlas-fase-14](https://github.com/WarleyXis/agente-pessoal-ia/tree/backup/atlas-fase-14) aponta para o commit `cc47222`. Para testar a versão anterior sem tocar na pasta de trabalho atual, crie outro checkout com `git worktree add --detach ../atlas-fase-14 origin/backup/atlas-fase-14` após `git fetch origin`. Cada pasta pode manter seu próprio `.env` e `data/`.
