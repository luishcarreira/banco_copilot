# Banco Copilot — Roteiro de Apresentação 🏦🤖

> Guia para apresentar o projeto em entrevista. Filosofia: **"simples, bem feito"** —
> cada peça é real, mínima e extensível, sem over-engineering. Tempo total: ~8–10 min de fala
> + demo. Os blocos têm tempo sugerido; corte os opcionais se o tempo apertar.

---

## Como usar as referências de código

Cada seção traz um bloco **📂 Mostrar no IDE** com o arquivo e o trecho (linhas) para abrir
enquanto você fala. A ideia **não** é colar código na apresentação — é apontar para o lugar
certo e **explicar a decisão de design**.

**Formato:** `src/.../arquivo.py` · linhas `X–Y` — o que comentar em voz alta.

**Demo visual:** siga a **seção 9** — roteiro passo a passo no `chat.html` (o que clicar, o que apontar, o que dizer).

**Ordem sugerida se quiser um tour rápido pelo repo:**

| Ordem | Arquivo | Por quê |
|------:|---------|---------|
| 1 | `graph/workflow.py` | O fluxo inteiro em um lugar |
| 2 | `graph/state.py` | O contrato entre os nós |
| 3 | `agents/supervisor_agent.py` | Roteamento determinístico |
| 4 | `graph/nodes/intent.py` | LLM + fallback heurístico |
| 5 | `agents/mcp_agent.py` + `tools/mcp_tool.py` | MCP in-process |
| 6 | `agents/compliance_agent.py` | Gate duro + LLM complementar |
| 7 | `api/routes/copilot.py` | Entrada HTTP + HITL |
| 8 | `services/langfuse_service.py` | Observabilidade |

---

## 0. Pitch de abertura (30s)

> "O Banco Copilot é um assistente corporativo interno para um banco. Um analista de crédito,
> risco ou cobrança faz uma pergunta em linguagem natural — *'quais clientes têm exposição
> acima de R$ 1 milhão?'* — e o sistema interpreta a intenção, planeja a execução, aciona o
> agente certo, consulta as fontes de dados e devolve uma resposta estruturada e auditável.
>
> A ideia central que eu quis provar não é 'usar um LLM', é **arquitetar um sistema
> multi-agente de produção**: determinístico onde precisa ser, observável de ponta a ponta,
> e que **nunca quebra** — funciona até sem chave de API."

📂 **Mostrar no IDE (opcional):** `src/banco_copilot/api/routes/copilot.py` · linhas `82–95`
— comentar que toda pergunta entra por `POST /copilot/query` e dispara o grafo.

---

## 1. A arquitetura em uma frase (1 min)

> "FastAPI recebe a request, um **grafo LangGraph** orquestra o fluxo, um **Supervisor** roteia
> para agentes especializados, que usam **skills reutilizáveis** sobre **tools desacopladas**
> (Postgres, MCP, RAG), tudo instrumentado no **Langfuse**."

```
FastAPI (REST + JWT)
   → LangGraph StateGraph  (orquestrador)
       → Supervisor  (roteamento determinístico intenção→agente)
           → Agentes: SQL · Risk · Compliance · Report · MCP
               → Skills reutilizáveis
                   → Tools: Postgres · MCP · RAG
                       → PostgreSQL + pgvector
   ⤷ traces/tokens/custo → Langfuse   |   logs JSON → structlog   |   /metrics → Prometheus
```

**Stack:** Python 3.11, FastAPI, LangGraph, LangChain (OpenAI), SQLAlchemy 2 async,
PostgreSQL + pgvector, MCP, RAG (langchain-postgres + flashrank), Langfuse, Redis, Docker, Pytest.
**Padrões:** Clean Architecture, SOLID, DDD simplificado, Repository Pattern, Injeção de Dependência.

📂 **Mostrar no IDE:**

| Arquivo | Linhas | O que explicar |
|---------|--------|----------------|
| `graph/dependencies.py` | `29–47` | Contêiner de deps montado **por request** (sessão, agentes, tools) |
| `api/deps.py` | *(abrir)* | Onde FastAPI monta `GraphDependencies` a partir da sessão do banco |
| `config.py` | `107–119` | Flags `llm_active`, `langfuse_active`, `redis_active` — tudo desligável |

> Diga: "A arquitetura em camadas não é slide — está no `GraphDependencies`: settings, repos,
> agentes e checkpointer injetados de fora, sem singleton global."

---

## 2. O coração: o fluxo de uma pergunta (2–3 min)

> "Quando chega uma pergunta, ela atravessa um **StateGraph linear de 7 nós**. Cada nó é uma
> função async pura que recebe o estado e devolve um delta."

```
START → Intent Analysis → Planning → Skill Selection → Data Retrieval
      → Risk Analysis → Report Generation → Response Validation → END
```

O estado (`CopilotState`) é um dicionário que vai sendo enriquecido:
`question → intent → plan → selected_skills → retrieved_data → risk_assessment →
generated_report → final_response`, mais um **`trace`** das etapas (ótimo para depurar e mostrar
na UI).

Nó a nó:
1. **Intent Analysis** — classifica a intenção e extrai parâmetros (valor, segmento, dias,
   `customer_id`). Usa LLM com prompt versionado; **cai para heurística por palavra-chave** se
   não houver LLM.
2. **Planning** — descreve o plano de execução (LLM ou template).
3. **Skill Selection** — o **Supervisor** mapeia a intenção → (agente, skills). Determinístico.
4. **Data Retrieval** — o agente escolhido busca os dados (SQL via skills, ou MCP).
5. **Risk Analysis** — calcula métricas de risco da carteira.
6. **Report Generation** — monta o texto da resposta.
7. **Response Validation** — **Compliance** valida e libera a resposta final.

> **Detalhe de design que vale citar:** o grafo é **recompilado por request** com as
> dependências daquela request (a sessão de banco, por exemplo). Isso mantém a aplicação
> **stateless e escalável** — nada de estado global compartilhado entre requests.

📂 **Mostrar no IDE:**

| Nó | Arquivo | Linhas | O que explicar |
|----|---------|--------|----------------|
| Grafo inteiro | `graph/workflow.py` | `30–51` | 7 nós, arestas lineares, `compile(checkpointer=…)` |
| Execução | `graph/workflow.py` | `54–64` | `run_workflow` — estado inicial + `thread_id` para memória |
| Estado | `graph/state.py` | `13–55` | TypedDict — contrato entre nós; note `trace` e campos HITL |
| Intent | `graph/nodes/intent.py` | `87–117` | `try` LLM → `except` heurística; nunca quebra |
| Fallback | `graph/nodes/intent.py` | `55–84` | Regex de valor, segmento, `customer_id` — funciona offline |
| Skill Selection | `graph/nodes/skill_selection.py` | `11–18` | Uma linha: `supervisor.route(intent)` |
| Validação final | `graph/nodes/response_validation.py` | `11–51` | Compliance + citações RAG + histórico |

> **Roteiro de fala:** abra `workflow.py`, role as linhas `42–49` com o dedo no fluxo.
> Depois abra `state.py` e diga "cada nó só devolve um pedaço desse dicionário".
> Por fim, `intent.py` linha `109` — "aqui está o graceful degradation".

---

## 3. Os agentes e por que são determinísticos (1–2 min)

> "Tem um equívoco comum de achar que 'multi-agente' significa 'vários LLMs decidindo'. Eu fiz
> o contrário no que importa: **o roteamento é determinístico e testável**."

- **Supervisor** (`supervisor_agent.py`): um mapa `intenção → Route(agente, skills)`. Sem LLM.
  Isso torna o roteamento **auditável e 100% testável** — num banco, previsibilidade é requisito.
- **SQL Agent** — executa as skills de dados (exposição, inadimplência, perfil).
- **Risk Agent** — calcula a **Perda Esperada** pela fórmula regulatória `EL = Σ(PD · LGD · EAD)`.
  Cálculo determinístico; o LLM só *interpreta* o número depois.
- **Report Agent** — resumo executivo / relatório do conselho.
- **Compliance Agent** — validação (ver bloco 5).
- **MCP Agent** — integrações via Model Context Protocol (ver bloco 4).

> As **skills** (`skills/`) são unidades reutilizáveis: a mesma `CalculatePortfolioRisk` é usada
> pelo Risk Agent no request **e** pelo worker de background. Recebem um `SkillContext`
> (repos + LLM + tools) — desacopla a *capacidade* de *quem a invoca*.

📂 **Mostrar no IDE:**

| Peça | Arquivo | Linhas | O que explicar |
|------|---------|--------|----------------|
| Mapa de rotas | `agents/supervisor_agent.py` | `24–42` | `_ROUTING` — política centralizada, zero LLM |
| Roteamento | `agents/supervisor_agent.py` | `48–54` | Fallback para `UNKNOWN` se intenção inválida |
| Skill base | `skills/base.py` | `22–45` | `SkillContext` + contrato `Skill.run()` |
| Risco (cálculo) | `skills/risk_skill.py` | `16–37` | Fórmula `EL = PD × LGD × EAD` — puro Python |
| Risco (LLM) | `agents/risk_agent.py` | `21–36` | Métricas primeiro; LLM só interpreta (ou template) |
| Worker reutiliza skill | `worker.py` | `26–36` | Mesma `CalculatePortfolioRisk`, outro processo |

> **Roteiro de fala:** "Olhem o `_ROUTING` — isso é testável com um dict. O LLM não decide
> para onde vai a pergunta; ele só ajuda a *entender* a pergunta no nó de intent."

---

## 4. MCP — o que costuma chamar atenção (1–2 min)

> "Implementei um **servidor MCP próprio** que expõe as capacidades do banco como ferramentas
> padronizadas — perfil do cliente, limite, contratos, risk score, resumo de carteira —
> consumíveis por qualquer cliente MCP (inclusive um IDE ou outro assistente)."

- **Servidor** (`mcp/server.py`): FastMCP, 5 tools, roda standalone via stdio
  (`python -m banco_copilot.mcp.server`).
- **No request path**, o `MCP Agent` usa uma **fachada in-process** que espelha exatamente as
  mesmas 5 tools — escolha consciente: **sem subprocesso no caminho crítico** (robustez e
  latência), mantendo paridade de interface para trocar pelo protocolo real quando fizer sentido.
- Seleção por parâmetro: com `customer_id` → monta um **dossiê do cliente**
  (perfil + limite + contratos + risco); sem ele → resumo da carteira.
- Quando o RAG está ligado, o agente devolve **citações de política** que vão para a resposta —
  rastreabilidade.

📂 **Mostrar no IDE:**

| Camada | Arquivo | Linhas | O que explicar |
|--------|---------|--------|----------------|
| Servidor MCP | `mcp/server.py` | `31–44` | FastMCP + `@mcp.tool()` — protocolo real |
| Fachada in-process | `tools/mcp_tool.py` | `1–12` | Docstring explica a escolha arquitetural |
| Paridade | `tools/mcp_tool.py` | `37–42` | Mesmo shape de retorno que o servidor |
| Agente | `agents/mcp_agent.py` | `32–43` | `customer_id` → dossiê; senão → carteira |
| RAG + citações | `agents/mcp_agent.py` | `45–54` | Contexto de política com `source`/`chunk_index` |

> **Roteiro de fala:** compare lado a lado `mcp/server.py` e `tools/mcp_tool.py` —
> "mesma interface, duas formas de consumir: protocolo externo vs. in-process no hot path".

---

## 5. Compliance + Human-in-the-Loop (1 min)

> "Em banco, compliance não pode ser 'o LLM disse que tá ok'. Então fiz em camadas:"

- **Gate determinístico (hard block):** regex bloqueia vazamento de documento não mascarado
  (CPF/CNPJ). Esse bloqueio **sempre prevalece**.
- **Validação semântica via LLM (opcional):** complementa com o prompt `compliance_validation`;
  pode *endurecer* a decisão, **nunca liberar** o que foi barrado. Sem LLM, cai no determinístico.
- **Human-in-the-Loop:** decisões de crédito ("aprovar crédito", "conceder limite") são
  **retidas automaticamente** (`pending_approval`), gravadas em `report_approvals` e só liberadas
  via `POST /copilot/approval/{id}/approve|reject`.

📂 **Mostrar no IDE:**

| Camada | Arquivo | Linhas | O que explicar |
|--------|---------|--------|----------------|
| Regex hard block | `agents/compliance_agent.py` | `18–19`, `42–45` | CPF/CNPJ não mascarado → reprova |
| Termos HITL | `agents/compliance_agent.py` | `21–22`, `47–49` | "conceder limite" → flag de aprovação |
| LLM complementar | `agents/compliance_agent.py` | `51–57` | `approved = approved and llm_approved` |
| Montagem resposta | `graph/nodes/response_validation.py` | `16–26` | Retém ou anota compliance na resposta |
| Persistência HITL | `api/routes/copilot.py` | `119–149` | Cria `approval_id`, retorna `pending_approval` |
| Aprovar/rejeitar | `api/routes/copilot.py` | `242–279` | Endpoints REST para o revisor humano |

> **Roteiro de fala:** linha `57` do compliance — "o LLM só pode piorar, nunca anular o gate".
> Depois pule para `copilot.py` linha `119` — "aqui a API para o fluxo e espera um humano".

---

## 6. Observabilidade / Telemetria (1–2 min)

> "Observabilidade não foi enfeite: dá pra abrir o Langfuse e ver **cada trace, com tokens,
> custo e latência por etapa**."

- **Langfuse** (`langfuse_service.py`): instala o *callback handler* do LangChain nas chamadas
  ao LLM → traces, spans, prompts, inputs/outputs, **tokens, custo, latência**. Cada usuário demo
  vira um `user_id` distinto no painel.
- **Logs estruturados** (JSON via `structlog`) — startup loga as flags ativas (LLM, RAG, Redis…).
- **Prometheus** em `/metrics`; **`/health`** expõe o estado de cada recurso
  (`llm_active`, `rag_enabled`, `langfuse_active`, `redis_active`).
- *(Se quiser mostrar profundidade técnica)* o handler do Langfuse v2 importa de módulos que o
  **LangChain 1.x removeu**; escrevi um **shim de compatibilidade idempotente** que remapeia os
  caminhos legados para o `langchain_core`. É o tipo de detalhe "simples bem feito": uma função
  pequena que evita travar a stack inteira.

📂 **Mostrar no IDE:**

| Peça | Arquivo | Linhas | O que explicar |
|------|---------|--------|----------------|
| Shim LangChain | `services/langfuse_service.py` | `20–61` | Compat v2 handler + LangChain 1.x |
| No-op seguro | `services/langfuse_service.py` | `64–72` | Sem chaves → não inicializa client |
| Trace na query | `api/routes/copilot.py` | `97–104`, `151–159` | `start_trace` / `end_trace` + scores |
| Métricas | `api/routes/copilot.py` | `32–34`, `109` | Counter por intent + histogram de latência |
| Health | `api/routes/health.py` | *(abrir)* | Flags de cada recurso ativo/inativo |
| User distinto | `config.py` | `96–105` | Dois usuários demo → dois `user_id` no Langfuse |

> **Roteiro de fala:** se o tempo apertar, mostre só o shim (`langfuse_service.py:20–61`) como
> exemplo de "resolver incompatibilidade sem forkar a lib".

---

## 7. Docker — sobe tudo com um comando (1 min)

> "`docker compose up --build` levanta o ambiente completo."

| Serviço     | Papel                                                              |
|-------------|-------------------------------------------------------------------|
| `postgres`  | `pgvector/pgvector:pg16` — **schema + seed automáticos** na 1ª subida; healthcheck |
| `redis`     | cache distribuído (TTL por repositório); healthcheck              |
| `api`       | FastAPI/uvicorn na porta 8000                                     |
| `worker`    | job de background (snapshot de risco a cada 60s)                  |
| `langfuse`  | painel de observabilidade na porta 3000                          |

- `depends_on` com `condition: service_healthy` — a API só sobe quando o Postgres está pronto.
- **Imagem com usuário não-root**, segredos via `.env`.
- O **worker** é um processo separado que reusa a skill `CalculatePortfolioRisk` para emitir um
  snapshot de risco da carteira em log — esqueleto para jobs reais (alertas, ETL, reprocessamento).

📂 **Mostrar no IDE:**

| Arquivo | Linhas | O que explicar |
|---------|--------|----------------|
| `docker-compose.yml` | `14–22` | Init scripts montados em `/docker-entrypoint-initdb.d/` |
| `docker-compose.yml` | `52–57` | `depends_on: service_healthy` — ordem de subida |
| `docker-compose.yml` | `59–70` | Worker separado, mesmo Dockerfile |
| `worker.py` | `47–52` | Loop a cada 60s, log estruturado do snapshot |
| `.env.example` | *(abrir)* | Todas as flags documentadas — nada hard-coded |

---

## 8. "Simples, bem feito" — as decisões que eu defendo (1 min)

Os 4 pontos que resumem a filosofia (cite 2–3):

1. **Graceful degradation em tudo.** Sem `OPENAI_API_KEY` → heurísticas + templates. Sem chaves
   Langfuse → no-op. Sem Redis → segue sem cache. **A demo nunca quebra.**
2. **Determinístico onde importa.** Roteamento e cálculos de risco não dependem do LLM →
   previsível, testável, auditável. O LLM entra para *linguagem*, não para *decisão crítica*.
3. **Desacoplamento real.** Clean Architecture + Repository Pattern + skills/tools desacopladas.
   Trocar Postgres por outra fonte, ou a tool MCP in-process pelo protocolo, é local.
4. **Qualidade verificável.** **126 testes, 91% de cobertura**, rodando **sem banco e sem LLM
   reais** (repos fake) — suíte rápida e determinística.

📂 **Mostrar no IDE (escolha 1–2 exemplos):**

| Decisão | Arquivo | Linhas | Frase pronta |
|---------|---------|--------|--------------|
| Degradação LLM | `services/llm_service.py` | `7–9`, `23–25` | `LLMUnavailableError` → nós caem no determinístico |
| Flags | `config.py` | `111–119` | Propriedades `*_active` — liga/desliga sem mudar código |
| Testável | `tests/test_agents.py` | *(abrir)* | Supervisor testado sem LLM nem banco |
| Shim mínimo | `services/langfuse_service.py` | `20–30` | Uma função resolve incompatibilidade de stack |

---

## 9. Demo roteirizada (3–4 min) — faça nesta ordem

### Preparação (antes de falar)

1. Suba o ambiente: `docker compose up --build` (espere Postgres + API ficarem healthy).
2. Abra **três abas** lado a lado:
   - `chat.html` — duplo-clique no arquivo ou *Live Server*; não precisa de build
   - `http://localhost:8000/health` — confirma flags (opcional; a UI já mostra)
   - `http://localhost:3000` — Langfuse (login padrão do compose)
3. No `chat.html`, confirme **URL da API** = `http://localhost:8000`.

> **Dica:** se a bolinha de health ficar vermelha, a API ainda não subiu — espere o compose terminar.

---

### Mapa rápido da UI (`chat.html`)

| Elemento | Onde fica | Para que serve na demo |
|----------|-----------|------------------------|
| Login overlay | Tela inicial | JWT + credenciais demo |
| **Bolinha verde** (`#health-dot`) | Header, canto direito | Hover → tooltip `LLM \| RAG \| Langfuse` |
| **Switch analista / gerente** | Header | Troca `user_id` no Langfuse sem relogar |
| **Thread badge** | Header, ao lado do título | Clique → copia `thread_id` (memória conversacional) |
| **＋ Nova sessão** | Sidebar esquerda | Novo `thread_id` — use no passo de memória |
| **Chips de sugestão** | Tela vazia (centro) | Preenchem o input com perguntas prontas |
| **Chips da resposta** | Abaixo de cada resposta | `intent` · `agent` · `✅ Compliance OK` |
| **▶ Detalhes** | Abaixo dos chips | Plano, skills, trace, JSON bruto |
| **Dossiê do cliente** | Dentro da resposta MCP | Cards de perfil, saldo, rating, contratos |

---

### Fluxo no `chat.html` — siga na ordem

#### Passo 0 · Entrar (30s)

1. Na overlay de login, deixe **analista** / **copilot123** / `http://localhost:8000`.
2. Clique **Entrar** → overlay some; aparece tela vazia com chips de sugestão.
3. **Passe o mouse** na bolinha verde do header → leia o tooltip em voz alta:
   *"LLM ativo, RAG inativo, Langfuse ativo — tudo configurável por env."*
4. Aponte o **thread badge** (`Thread: abc12345…`) — *"cada sessão tem um ID; é isso que alimenta a memória no Postgres."*

> **O que dizer:** "A UI é HTML puro — só consome a API REST. Tudo que importa está no backend."

---

#### Passo 1 · SQL Agent + trace (1 min)

1. Clique no chip **`Clientes com exposição acima de R$1M`** (preenche o input).
2. Clique **Enviar ▶** → aparece "Processando…" enquanto o grafo roda.
3. Na resposta, **aponte os 3 chips**:
   - `credit_exposure` (intent)
   - `sql` (agente)
   - `✅ Compliance OK`
4. Clique **▶ Detalhes** → expanda e comente, nesta ordem:
   - **Plano** — o que o sistema decidiu fazer
   - **Skills** — `GetCreditExposure`
   - **Trace** — sequência `intent:… → select:sql:… → … → validate`
   - *(opcional)* **Dados recuperados** — JSON bruto da skill

> **O que dizer:** "Isso que vocês veem no trace é o mesmo `CopilotState.trace` que eu mostro no código."

---

#### Passo 2 · MCP + dossiê visual (1 min)

1. Clique no chip **`Mostre o perfil do cliente 1`** → **Enviar ▶**.
2. Na resposta, **role até o bloco "🗂️ Dossiê do cliente"** (renderizado pela UI, não é LLM inventando):
   - Card **Cliente** — nome, documento mascarado, segmento, gerente
   - Card **Saldo devedor** — valor + nº de operações
   - Card **Risco** — rating, PD, LGD, EAD
   - Lista **📄 Contratos** — produto, vencimento, status colorido
3. Abra **▶ Detalhes** → mostre `agent: mcp` e o JSON em `data.mcp.customer_dossier`.

> **O que dizer:** "Quatro tools MCP montaram esse dossiê — perfil, limite, contratos, risco. A UI só formata o que veio da API."

---

#### Passo 3 · Risco determinístico (45s) — *opcional se o tempo apertar*

1. Clique **`Expected loss total da carteira`** → **Enviar ▶**.
2. Chips esperados: `portfolio_risk` · `risk` · `✅ Compliance OK`.
3. Leia a resposta (interpretação do LLM ou template) e diga: *"O número veio da fórmula EL = PD × LGD × EAD — o LLM só explica."*

---

#### Passo 4 · Human-in-the-Loop (45s)

1. **Digite manualmente** (não há chip pronto):
   > `Conceder limite de R$ 10 milhões para o cliente 1`
2. **Enviar ▶** → a resposta deve começar com **⏳ … requer aprovação humana** e trazer um `approval_id`.
3. Abra **▶ Detalhes** → mostre as **Notas de Compliance** (*"decisão de crédito — requer aprovação humana"*).
4. *(Opcional, via curl/Postman)* aprove com `POST /copilot/approval/{id}/approve` — ou só mencione o endpoint.

> **O que dizer:** "Decisão de crédito nunca sai automática — fica pendente em `report_approvals` até um humano aprovar."

---

#### Passo 5 · Langfuse (1 min)

1. Abra `http://localhost:3000` → vá em **Traces**.
2. Filtre pela trace mais recente (`copilot_query`) — deve bater com a pergunta do Passo 1 ou 2.
3. Mostre: **tokens**, **custo**, **latência**, spans por etapa de LLM.
4. Confirme **`user_id: analista`** na trace.
5. Volte ao `chat.html` → clique **`gerente`** no switch do header (re-emite JWT).
6. Envie qualquer chip rápido → volte ao Langfuse → nova trace com **`user_id: gerente`**.

> **O que dizer:** "Dois usuários demo, dois IDs no painel — sem gambiarra, só troca de token."

---

#### Passo 6 · Memória conversacional (45s)

1. **Não** clique em "Nova sessão" — mantenha o mesmo thread.
2. Envie: **`E no segmento agro, quantos são?`** (referência à pergunta de exposição do Passo 1).
3. Observe que a resposta considera o contexto anterior (histórico no checkpointer).
4. Clique no **thread badge** → copia o UUID → diga: *"Esse ID persiste no Postgres; restart da API não perde."*
5. *(Opcional)* clique **＋ Nova sessão** → repita a pergunta de follow-up → contexto some.

> **O que dizer:** "Mesmo thread = mesma memória. Nova sessão = thread novo, slate limpo."

---

### Versão curta (2 min) — se o tempo apertar

| # | Ação no `chat.html` | Destaque |
|---|---------------------|----------|
| 1 | Login + hover na bolinha verde | Flags ativas |
| 2 | Chip **Clientes com exposição acima de R$1M** → **Detalhes** → trace | Grafo + SQL Agent |
| 3 | Chip **Mostre o perfil do cliente 1** → dossiê | MCP |
| 4 | Digitar **Conceder limite… cliente 1** | HITL |
| 5 | Langfuse → trace + trocar para **gerente** | Observabilidade |

---

### Resumo do que cada passo prova

| Passo | Capacidade demonstrada |
|-------|------------------------|
| 0 | Auth JWT, health, thread_id |
| 1 | Intent → Supervisor → SQL → trace auditável |
| 2 | MCP in-process, dossiê estruturado |
| 3 | Cálculo de risco determinístico |
| 4 | Compliance + aprovação humana |
| 5 | Langfuse ponta a ponta, multi-usuário |
| 6 | Memória via checkpointer + thread_id |

📂 **Código para cruzar com a demo (opcional, entre passos):**

| Passo demo | Abrir no IDE | O que conectar |
|------------|--------------|----------------|
| 0 — health tooltip | `api/routes/health.py` | Flags `llm_active`, `rag_enabled`, `langfuse_active` |
| 0 — thread badge | `chat.html` · linhas `856`, `1038–1043` | UUID gerado no front; enviado como `thread_id` |
| 1 — trace na UI | `graph/state.py` · `trace` | Campo `trace: list[str]` alimentado em cada nó |
| 1 — intent | `graph/nodes/intent.py` · `112` | `trace` += `"intent:credit_exposure"` |
| 2 — dossiê UI | `chat.html` · linhas `624–681` | `renderDossier()` formata `data.mcp.customer_dossier` |
| 2 — dossiê backend | `agents/mcp_agent.py` · `33–39` | 4 tools MCP montando o dossiê |
| 3 — risco | `skills/risk_skill.py` · `33–37` | Fórmula EL determinística |
| 4 — HITL | `api/routes/copilot.py` · `119–149` | Onde nasce o `approval_id` |
| 5 — user switch | `chat.html` · linhas `516–519`, `917–933` | Re-emite token → `user_id` distinto no Langfuse |
| 5 — trace Langfuse | `api/routes/copilot.py` · `97–104` | `start_trace(… user_id=_user)` |
| 6 — memória | `graph/workflow.py` · `51`, `61–62` | `checkpointer` + `thread_id` |

---

## 10. Se perguntarem… (cola de respostas)

- **"Por que LangGraph e não só chamadas encadeadas?"** Estado explícito + trace + checkpointer
  (memória conversacional via `thread_id`) + extensibilidade para nós condicionais/paralelos.
  → Apontar: `graph/state.py`, `graph/workflow.py:51`.
- **"Como escala?"** App stateless; grafo recompilado por request com sessão própria; cache em
  Redis; observabilidade pronta. Escala horizontal atrás de um load balancer.
  → Apontar: `graph/workflow.py:8–10`, `graph/dependencies.py`.
- **"E a memória conversacional?"** `AsyncPostgresSaver` do LangGraph — o estado sobrevive a
  restart do servidor; passa-se o mesmo `thread_id`.
  → Apontar: `api/deps.py` (montagem do checkpointer), `graph/workflow.py:61–62`.
- **"Segurança?"** JWT HS256, rate limiting (slowapi), validação Pydantic, segredos via env,
  container não-root, documentos sempre mascarados, decisão de crédito exige aprovação humana.
  → Apontar: `api/security.py`, `config.py:32–43`, `agents/compliance_agent.py:18–19`.
- **"O que faria a seguir?"** SQL dinâmico gerado por LLM **com sandbox** de validação de queries;
  trocar a tool MCP in-process pelo protocolo real sob uma flag; dashboards Langfuse versionados;
  retry/circuit breaker no cache.
- **"Onde está o 'simples bem feito'?"** Cada componente é a versão mínima **funcional e
  extensível** — não há abstração especulativa. Mostra o `langfuse_service` shim como exemplo.
  → Apontar: `services/langfuse_service.py:20–61`.

---

### Frase de encerramento (15s)

> "Resumindo: é um sistema multi-agente que eu tratei como **software de produção** — orquestração
> explícita, determinismo onde o negócio exige, observabilidade ponta a ponta e degradação
> graciosa. Pequeno em superfície, mas cada peça é real e pensada para crescer."
