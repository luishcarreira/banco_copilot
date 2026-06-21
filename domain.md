# Projeto: Banco Copilot

Você é um Arquiteto de Software Sênior especializado em Python, LangGraph, LangChain, Langfuse, MCP, FastAPI, PostgreSQL e IA Generativa.

Seu objetivo é construir um projeto completo chamado "Banco Copilot", simulando um assistente corporativo interno para instituições financeiras.

O projeto deve demonstrar competências avançadas em:

* Python Backend
* Arquitetura de Software
* FastAPI
* LangGraph
* Langfuse
* MCP (Model Context Protocol)
* Multi-Agent Systems
* RAG
* Prompt Engineering
* PostgreSQL
* Docker
* Testes Automatizados
* Observabilidade
* IA Generativa aplicada ao setor bancário

---

# Contexto de Negócio

O Banco Copilot é um assistente interno utilizado por analistas de crédito, risco, cobrança e operações.

O usuário pode realizar perguntas como:

"Quais clientes possuem exposição acima de R$ 1 milhão?"

"Monte um resumo executivo da carteira agro."

"Liste os clientes inadimplentes há mais de 90 dias."

"Quais operações apresentam maior risco atualmente?"

"Crie um relatório consolidado da carteira de crédito."

O sistema deve interpretar a intenção do usuário, planejar a execução, consultar múltiplas fontes de dados, executar ferramentas apropriadas e gerar uma resposta estruturada.

---

# Objetivos Técnicos

Demonstrar:

* Construção de agentes autônomos
* Orquestração de agentes com LangGraph
* Integração via MCP
* Observabilidade com Langfuse
* APIs REST em FastAPI
* Banco de dados PostgreSQL
* Skills reutilizáveis
* Ferramentas desacopladas
* Arquitetura escalável

---

# Arquitetura Geral

Implementar arquitetura baseada em:

FastAPI
↓
Banco Copilot API
↓
LangGraph Supervisor
↓
Agentes Especializados
↓
Skills
↓
MCP Tools
↓
PostgreSQL

---

# Estrutura de Diretórios

Criar a seguinte estrutura:

src/

api/
routes/

graph/
state.py
workflow.py
nodes/

agents/

supervisor_agent.py

sql_agent.py

risk_agent.py

compliance_agent.py

report_agent.py

mcp_agent.py

skills/

customer_skill.py

credit_skill.py

risk_skill.py

report_skill.py

tools/

postgres_tool.py

mcp_tool.py

rag_tool.py

services/

llm_service.py

langfuse_service.py

repositories/

tests/

docker/

docs/

---

# Banco de Dados

Utilizar PostgreSQL.

Criar tabelas:

customers

credit_operations

risk_analysis

overdue_installments

contracts

interaction_history

Inserir dados fictícios realistas.

Gerar script SQL completo.

---

# API

Criar endpoints:

POST /copilot/query

POST /copilot/report

GET /customers

GET /customers/{id}

GET /health

GET /metrics

Implementar OpenAPI automaticamente.

Adicionar documentação Swagger.

---

# LangGraph

Implementar State Graph.

Criar estado:

UserQuestion

ExecutionPlan

SelectedSkills

RetrievedData

GeneratedReport

FinalResponse

Workflow:

START

↓

Intent Analysis

↓

Planning

↓

Skill Selection

↓

Data Retrieval

↓

Risk Analysis

↓

Report Generation

↓

Response Validation

↓

END

---

# Multi-Agent Architecture

Implementar os seguintes agentes:

Supervisor Agent

Responsável por decidir qual agente executar.

SQL Agent

Responsável por consultar PostgreSQL.

Risk Agent

Responsável por analisar riscos financeiros.

Compliance Agent

Responsável por verificar regras e restrições.

Report Agent

Responsável por gerar relatórios executivos.

MCP Agent

Responsável por executar integrações externas.

---

# Skills Reutilizáveis

Criar skills independentes:

GetCustomerData

GetCreditExposure

GetOverdueCustomers

CalculatePortfolioRisk

GenerateExecutiveSummary

GenerateBoardReport

Todas as skills devem poder ser reutilizadas por múltiplos agentes.

---

# MCP

Implementar servidor MCP próprio.

Criar ferramentas MCP:

get_customer_profile

get_credit_limit

get_contracts

get_risk_score

get_portfolio_summary

Criar cliente MCP.

O Banco Copilot deve consumir essas ferramentas via protocolo MCP.

---

# RAG

Criar base documental contendo:

Política de Crédito

Manual de Compliance

Normas Internas

FAQ Operacional

Implementar:

Chunking

Embeddings

Vector Store

Retriever

Context Injection

Permitir perguntas sobre documentação interna.

---

# Langfuse

Instrumentar toda execução.

Registrar:

Traces

Spans

Prompts

Inputs

Outputs

Custos

Tokens

Latência

Criar dashboards e documentação de observabilidade.

---

# Prompt Engineering

Criar prompts separados para:

Intent Detection

Planning

Risk Analysis

Executive Reporting

Compliance Validation

Response Generation

Salvar prompts em arquivos separados.

---

# Testes

Implementar:

Testes Unitários

Testes de Integração

Testes dos Agentes

Testes das Skills

Testes da API

Cobertura mínima:

80%

Utilizar Pytest.

---

# Docker

Criar:

Dockerfile

docker-compose.yml

Serviços:

api

postgres

langfuse

worker

Configurar ambiente local totalmente funcional.

---

# Observabilidade

Adicionar:

Logs estruturados

Tracing

Métricas

Health Check

Monitoring

---

# Segurança

Implementar:

JWT Authentication

Rate Limiting

Input Validation

Secrets via Environment Variables

---

# README

Gerar README completo contendo:

Visão Geral

Arquitetura

Diagrama Mermaid

Fluxos

Instalação

Execução

Testes

Exemplos de Uso

Integração MCP

LangGraph

Langfuse

Roadmap

---

# Diferenciais

Adicionar:

Memória Conversacional

Human-in-the-Loop

Aprovação de Relatórios

Fallback entre modelos

Retry Policies

Error Handling

Cache

---

# Critérios de Qualidade

Seguir:

SOLID

Clean Architecture

DDD simplificado

Type Hints

Pydantic

Repository Pattern

Dependency Injection

Código pronto para produção

Documentação completa

Organização profissional

Não gerar código simplificado ou apenas exemplos.

Gerar implementação realista, modular, escalável e alinhada a padrões utilizados por bancos e fintechs.
