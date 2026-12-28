<!-- Este é o README: a primeira coisa que aparece ao abrir o repositório. -->

<p><img src="assets/banner.svg" alt="Agente pessoal de IA local para desktop" width="100%"></p>

Um agente de IA para Windows que conversa por texto ou voz e usa ferramentas do computador. O modelo roda localmente com o [Ollama](https://ollama.com), sem API paga. O nome do agente é configurável; o padrão é JARVIS.

**Status:** fase 14 de 20 concluída.

## O que ele faz

<!-- Lista conferida com backend/tools/registry.py -->
| Área | Ferramentas | Risco |
| --- | --- | --- |
| Sistema | ver a hora, listar arquivos | baixo |
| Visão | descrever o que está na tela | médio |
| Computador | abrir programas permitidos, clicar, digitar | alto |
| Navegador | abrir uma página | médio |
| Navegador | pesquisar na web | baixo |
| Código | ler arquivos, consultar o Git | baixo |
| Código | rodar os testes | médio |

Ferramentas de risco médio ou alto só rodam depois de uma aprovação no terminal. Quem decide isso é o código em `backend/core/security.py`, não o modelo.

O histórico das conversas fica salvo em SQLite, então o agente lembra do que foi dito entre uma execução e outra.

## Como rodar

Você precisa de Windows, Python, Node.js e Ollama instalados. Os comandos são para o PowerShell.

**1. Baixe os modelos de IA**

```powershell
ollama pull qwen2.5:3b
ollama pull moondream
```

**2. Prepare o projeto**

```powershell
git clone https://github.com/WarleyXis/agente-pessoal-ia.git
cd agente-pessoal-ia
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
Copy-Item .env.example .env
```

**3. Escolha como conversar**

```powershell
python -m backend.main         # texto, no terminal
python -m backend.voice_main   # voz
```

**4. Ou use a tela no navegador**

```powershell
uvicorn backend.api.app:app --reload
```

Em outro terminal:

```powershell
cd frontend
npm install
npm run dev
```

Depois abra `http://localhost:5173`. Os pedidos de aprovação continuam aparecendo no terminal da API.

## Configuração

<!-- Os valores padrão vêm do arquivo .env.example -->
| Variável no `.env` | Para que serve | Exemplo |
| --- | --- | --- |
| `AGENT_NAME` | nome do agente | `JARVIS` |
| `OLLAMA_MODEL` | modelo de conversa | `qwen2.5:3b` |
| `OLLAMA_VISION_MODEL` | modelo que descreve a tela | `moondream` |
| `OLLAMA_BASE_URL` | endereço do Ollama | `http://localhost:11434` |

## Organização

```text
backend/
  core/      agente, configuração, segurança e conexão com o modelo
  tools/     ferramentas que o agente pode usar
  memory/    histórico das conversas
  voice/     gravação, transcrição e fala
  api/       API com FastAPI
frontend/    tela de chat em React e TypeScript
tests/       31 testes com Pytest
```

Para rodar os testes: `pytest`

## Limitações conhecidas

- O modelo de 3 bilhões de parâmetros às vezes escolhe a ferramenta errada ou interpreta mal o resultado.
- A pesquisa na web pode ser bloqueada pela proteção contra robôs do buscador.
- Se as respostas começarem a se repetir, feche o agente e apague `data/memory.db`. Isso apaga o histórico.
