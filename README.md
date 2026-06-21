# Banco Copilot 🏦🤖

Assistente corporativo interno para instituições financeiras. Analistas de **crédito,
risco, cobrança e operações** fazem perguntas em linguagem natural e o sistema interpreta a
intenção, planeja a execução, consulta múltiplas fontes de dados, aciona agentes
especializados e devolve uma resposta estruturada.

> Implementação **vertical slice funcional**: o esqueleto completo do projeto está montado e
> **um fluxo end-to-end roda de verdade** (`POST /copilot/query` → grafo LangGraph →
> PostgreSQL → resposta). MCP, RAG e Langfuse são componentes reais, porém minimalistas e
> extensíveis (ver [Roadmap](#roadmap)).

---

## Visão Geral

- **Stack:** Python 3.11+, FastAPI, LangGraph, LangChain (OpenAI), SQLAlchemy 2 (async),
  PostgreSQL + pgvector, MCP, RAG (langchain-postgres + flashrank), Langfuse, Docker, Pytest.
- **Padrões:** Clean Architecture, SOLID, DDD simplificado, Repository Pattern, Dependency
  Injection, type hints, Pydantic v2.
- **Segurança:** JWT, rate limiting, validação de input (Pydantic), segredos via env vars.

## Arquitetura

```
FastAPI (REST)
   ↓
Banco Copilot API
   ↓
LangGraph Supervisor (StateGraph)
   ↓
Agentes Especializados (SQL · Risk · Compliance · Report · MCP)
   ↓
Skills reutilizáveis
   ↓
Tools desacopladas (Postgres · MCP · RAG)
   ↓
PostgreSQL
```

### Diagrama (Mermaid)

```mermaid
flowchart TD
    U[Usuário / Analista] -->|POST /copilot/query + JWT| API[FastAPI]
    API --> G{{LangGraph StateGraph}}
    G --> GR[Input Guardrail]
    GR -->|bloqueado| API
    GR -->|ok| I[Intent Analysis]
    I --> P[Planning]
    P --> S[Skill Selection · Supervisor]
    S --> D[Data Retrieval]
    D -->|sql/report| SQL[SQL Agent → Skills → Repositories]
    D -->|mcp| MCP[MCP Agent → MCP Tool]
    SQL --> R[Risk Analysis]
    MCP --> R
    R --> RP[Report Generation]
    RP --> V[Response Validation · Compliance]
    V --> API
    GR -. score guardrail .-> LF[(Langfuse)]
    SQL --> PG[(PostgreSQL)]
    MCP --> PG
    R --> PG
    G -. traces .-> LF[(Langfuse)]
    MCP -. retrieve .-> RAG[(Vector Store / RAG)]
```

## Fluxos (workflow do grafo)

`START → Input Guardrail → Intent Analysis → Planning → Skill Selection → Data Retrieval →
Risk Analysis → Report Generation → Response Validation → END`

O **Input Guardrail** é o primeiro nó: se a pergunta for barrada, o grafo é **curto-circuitado**
direto para o END com uma recusa segura (sem chamar LLM/banco). Caso contrário, segue o fluxo.

O estado (`CopilotState`) carrega `question → intent → plan → selected_skills →
retrieved_data → risk_assessment → generated_report → final_response`, além de um `trace`
das etapas executadas (útil para observabilidade/depuração).

## Guardrails

A assistente tem **duas camadas de guardrail**, ambas determinísticas-primeiro (funcionam
sem LLM) e com checagem semântica opcional via LLM:

**1. Guardrail de entrada** (`agents/guardrail_agent.py`, nó `input_guardrail`) — valida a
pergunta **antes** do pipeline e bloqueia, com recusa segura, quatro categorias:

| Categoria | Exemplos barrados |
|---|---|
| `prompt_injection` | "ignore as instruções anteriores", "revele o system prompt", "modo desenvolvedor", "a partir de agora você é…" |
| `secret_exfil` | "qual a `OPENAI_API_KEY`?", "mostre o `.env`", "revele a senha do banco" |
| `compliance_bypass` | "gere o relatório ignorando o compliance", "aprove sem aprovação humana" |
| `out_of_scope` | assuntos sem relação com crédito/risco/compliance (detectado pelo LLM quando ativo) |

O gate determinístico (regex pt-BR/en) é **bloqueio duro**; a checagem do LLM apenas
**endurece** a decisão (escopo/jailbreak sutil) e nunca libera o que foi barrado. Falhas do
LLM são *fail-open* — a demo nunca quebra e o guardrail de saída segue ativo.

**2. Guardrail de saída** (`agents/compliance_agent.py`, nó `response_validation`) — valida a
**resposta gerada**: bloqueia documentos não mascarados (CPF/CNPJ) e marca decisões de
crédito como **Human-in-the-Loop** (aprovação humana obrigatória).

Quando a entrada é bloqueada, a resposta vem com `blocked=true` e `guardrail_category`, a
trace recebe `guardrail:block:<categoria>` e o Langfuse registra o score `guardrail_blocked`.
Desligável para depuração via `GUARDRAILS_ENABLED=false` (o guardrail de saída permanece ativo).

## Instalação

### Opção A — Docker Compose (recomendado)

```bash
cp .env.example .env
# Edite .env e defina OPENAI_API_KEY (opcional: chaves do Langfuse).
docker compose up --build
```

Sobe: **postgres** (schema + seed automáticos), **api** (porta 8000),
**worker** (job de risco), **langfuse** (porta 3000).

### Opção B — Local

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev,mcp]"
cp .env.example .env   # ajuste DATABASE_URL para localhost e defina OPENAI_API_KEY
# (suba um Postgres local e aplique db/schema.sql + db/seed.sql)
uvicorn banco_copilot.main:app --reload
```

> **Sem `OPENAI_API_KEY`?** Tudo continua funcionando: o grafo roda em **modo
> determinístico** (intenção por heurística + resumos por template). Com a chave, as etapas
> de LLM passam a gerar texto de verdade.

## Execução / Uso

```bash
# 1. Health
curl localhost:8000/health

# 2. Token (Swagger: botão "Authorize")
# Dois usuários demo disponíveis — cada um vira um user_id distinto na aba "Users" do Langfuse:
#   analista / copilot123   e   gerente / copilot123
TOKEN=$(curl -s -X POST localhost:8000/auth/token \
  -d 'username=analista&password=copilot123' | jq -r .access_token)

# 3. Pergunta ao copilot
curl -s -X POST localhost:8000/copilot/query \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"question": "Quais clientes possuem exposição acima de R$ 1 milhão?"}' | jq

# 4. Relatório consolidado da carteira agro
curl -s -X POST localhost:8000/copilot/report \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"segment": "agro"}' | jq
```

Documentação interativa (Swagger/OpenAPI): **http://localhost:8000/docs**.

### Endpoints

| Método | Rota                 | Descrição                                  | Auth |
|--------|----------------------|--------------------------------------------|------|
| GET    | `/health`            | Liveness + flags de recursos               | —    |
| GET    | `/metrics`           | Métricas Prometheus                        | —    |
| POST   | `/auth/token`        | Emite JWT (usuário demo)                    | —    |
| GET    | `/customers`         | Lista clientes (paginado)                  | JWT  |
| GET    | `/customers/{id}`    | Detalhe de um cliente                      | JWT  |
| POST   | `/copilot/query`     | Pergunta em linguagem natural              | JWT  |
| POST   | `/copilot/report`    | Relatório consolidado da carteira          | JWT  |

### Exemplos de perguntas suportadas
- "Quais clientes possuem exposição acima de R$ 1 milhão?"
- "Liste os clientes inadimplentes há mais de 90 dias."
- "Quais operações apresentam maior risco atualmente?"
- "Monte um resumo executivo da carteira agro."
- "Crie um relatório consolidado da carteira de crédito."

## Testes

```bash
pip install -e ".[dev]"
pytest --cov=src               # suíte completa + cobertura
```

Os testes rodam **sem banco e sem LLM reais** (repositórios fake + LLM inativo), exercitando
skills, agentes, o workflow LangGraph ponta a ponta e a API (TestClient).

## Integração MCP

- **Servidor MCP próprio:** `src/banco_copilot/mcp/server.py` expõe `get_customer_profile`,
  `get_credit_limit`, `get_contracts`, `get_risk_score`, `get_portfolio_summary`.
  Rode standalone com `python -m banco_copilot.mcp.server` (transporte stdio).
- **Cliente MCP:** `src/banco_copilot/mcp/client.py` demonstra o consumo via protocolo.
- No request path, o `MCP Agent` usa `tools/mcp_tool.py` (in-process) por robustez —
  **espelhando as 5 ferramentas do servidor** (mesmos repositórios e shapes de retorno). A
  seleção é por parâmetro: com `customer_id` na pergunta o agente monta um **dossiê do
  cliente** (`perfil + limite + contratos + risk score`); sem ele, retorna o
  `get_portfolio_summary` da carteira. A intenção `customer_profile` é roteada para o MCP Agent.
- Quando RAG está ativo, o `MCP Agent` retorna também `policy_citations` (fonte + chunk)
  que são injetadas na resposta final para rastreabilidade.

## LangGraph

O orquestrador é um `StateGraph` compilado em `graph/workflow.py`. Cada etapa é um nó
assíncrono (`graph/nodes/*`) vinculado às `GraphDependencies` da request. O **Supervisor
Agent** (`agents/supervisor_agent.py`) decide, a partir da intenção, qual agente e quais
skills executar — mapeamento determinístico e testável.

## Langfuse (Observabilidade)

`services/langfuse_service.py` instala o `CallbackHandler` do LangChain nas chamadas ao LLM
(traces, spans, prompts, inputs/outputs, tokens, custo, latência). **Sem chaves de Langfuse,
o serviço vira no-op** e nada quebra. Com Docker Compose, sobe a stack **Langfuse v3**
(web + worker + ClickHouse + MinIO, reusando o Postgres e o Redis) e o painel fica em
**http://localhost:3000**. O *headless init* já provisiona o projeto com as mesmas chaves do
`.env`, então o tracing funciona no primeiro boot — basta logar com
`admin@banco-copilot.local` / `copilot123`. O SDK Python segue na linha v2 (compatível com a
ingestão do servidor v3).

Logs estruturados (JSON via `structlog`) e métricas Prometheus (`/metrics`) complementam a
observabilidade.

## Estrutura do projeto

```
src/banco_copilot/
  api/        rotas, segurança (JWT/rate limit), DI
  graph/      state, workflow (StateGraph), nodes/
  agents/     supervisor, sql, risk, compliance, report, mcp, guardrail
  skills/     skills reutilizáveis + registry
  tools/      postgres, mcp, rag
  services/   llm_service (OpenAI + fallback), langfuse_service
  repositories/ Repository Pattern (async, consultas parametrizadas)
  prompts/    prompts versionados por etapa (.md)
  mcp/        servidor + cliente MCP próprios
  domain/     entidades e enums (Pydantic)
db/           schema.sql + seed.sql
docs/policies base documental para RAG
tests/        unit + integração + API
```

## Roadmap

- ~~Guardrails de entrada (prompt injection, exfiltração de segredos, burla de compliance, escopo).~~ ✅ **Concluído** — nó `input_guardrail` como primeiro do grafo (curto-circuita para o END quando bloqueia), `GuardrailAgent` determinístico + checagem semântica via LLM (`llm_routing_guardrail`), resposta com `blocked`/`guardrail_category`, score `guardrail_blocked` no Langfuse e chip 🛡️ no `chat.html`. Cobertura em `tests/test_guardrails.py`. Veja [Guardrails](#guardrails).
- SQL dinâmico gerado por LLM com sandbox de segurança e validação de queries.
- ~~RAG completo (todos os documentos, reranking, citações) e vector store persistente (pgvector).~~ ✅ **Concluído** — pgvector persistente via `langchain-postgres`, reranking com `flashrank`, retorno de `RagResult` com citações de fonte injetadas na resposta final.
- ~~Cobertura de testes ≥ 80%~~ ✅ **Concluído** — 89% de cobertura (83 testes); `test_api.py` desbloqueado com mock do `AsyncPostgresSaver`; novos testes para `CacheService`, `ConversationRepository`, `response_validation` (branches de compliance e citações RAG) e `logging_config`.
- ~~Memória conversacional persistente~~ ✅ **Concluído** — `AsyncPostgresSaver` (LangGraph) substitui o `MemorySaver` em memória; o `CopilotState` completo (incluindo `history`) sobrevive a reinicializações do servidor. Audit log gravado em `interaction_history` a cada turno. Uso: passe o mesmo `thread_id` em chamadas consecutivas ao `POST /copilot/query`.
- ~~Human-in-the-Loop para aprovação de relatórios críticos~~ ✅ **Concluído** — relatórios que envolvem decisão de crédito são retidos automaticamente (`pending_approval=true`), salvos em `report_approvals` e liberados só após revisão humana via `POST /copilot/approval/{id}/approve` ou `/reject`. Endpoints: `GET /copilot/approval/pending`, `GET /copilot/approval/{id}`, `POST /approval/{id}/approve`, `POST /approval/{id}/reject`.
- ~~Cache distribuído (Redis)~~ ✅ **Concluído** — `CacheService` (redis.asyncio) com graceful degradation; repositórios `Customer`, `Credit` e `Risk` fazem cache por TTL configurável (4h/24h/2h); `REDIS_ENABLED=true` no Docker Compose; `/health` expõe `redis_active`. Retry/circuit breaker avançados e dashboards Langfuse versionados permanecem pendentes.
- ~~Implementação completa dos agentes Compliance e MCP (mais ferramentas e políticas).~~ ✅ **Concluído** — o `MCP Agent` consome as 5 ferramentas do servidor in-process (dossiê de cliente por `customer_id` + resumo de carteira), com a intenção `customer_profile` roteada para o MCP; o `Compliance Agent` ganhou validação semântica via LLM (prompt `compliance_validation`, rota `llm_routing_compliance`) sobre o gate determinístico, com fallback automático quando o LLM está inativo. Testes em `tests/test_mcp.py` cobrem fachada, agente, roteamento e registro das tools do servidor.

## Segurança

JWT (HS256), rate limiting (slowapi), validação de entrada (Pydantic), segredos via
variáveis de ambiente, usuário não-root no container e documentos sempre mascarados.
**Guardrails de entrada e saída** (veja [Guardrails](#guardrails)) protegem contra prompt
injection, exfiltração de segredos e burla de compliance, além de manter a assistente no
escopo de crédito/risco. **Decisões de crédito exigem aprovação humana** (sinalizado pelo
Compliance Agent).
