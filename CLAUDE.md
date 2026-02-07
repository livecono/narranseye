# Narranseye - AI Code Review System for SSD Firmware

## Project Overview
Receives Bitbucket Server/DC PR data via a proxy REST API and uses on-premise
LLM (OpenAI-compatible) endpoints to review C++ SSD firmware code. Uses a
multi-stage pipeline with parallel specialized agents to minimize false alarms
and maximize recall of real bugs.

## Tech Stack
- **Runtime**: Python 3.12+, FastAPI
- **Package Manager**: uv
- **DB**: MySQL (aiomysql) + SQLAlchemy 2.0 async + Alembic
- **LLM**: OpenAI-compatible API (openai SDK)
- **Templates**: Jinja2 (prompt templates in `config/prompts/`)
- **Config**: pydantic-settings (.env) + YAML + DB runtime overrides
- **Test**: pytest + pytest-asyncio

## Commands
```bash
# Install dependencies
uv sync

# Run server
uv run uvicorn app.main:app --reload

# Run all tests
uv run pytest

# Run specific test file
uv run pytest tests/test_core/test_diff_parser.py -v

# Lint & format
uv run ruff check .
uv run ruff format .
```

## Architecture

### Pipeline Stages
1. **Quick Scan** (fast model): classify files by risk level, decide which agents to activate
2. **Parallel Review** (powerful models): run specialized agents concurrently
   - Bug Detector, Memory Safety, Concurrency, SSD Domain
3. **Synthesis** (powerful model): deduplicate, filter false alarms, generate PR summary

### Key Patterns
- `ReviewContext` is the shared data object that flows through all stages
- Agents extend `BaseAgent` ABC in `app/agents/base.py`
- Pipeline config is YAML-based (`config/pipeline.yaml`) with DB overrides
- LLM endpoints are configured in `config/llm_endpoints.yaml`
- Prompt templates use Jinja2 with `system`/`user` blocks

### Directory Structure
- `app/pipeline/` - Pipeline engine and stages
- `app/agents/` - Review agents (base + builtin implementations)
- `app/llm/` - LLM client, pool, retry/circuit breaker
- `app/prompts/` - Template engine and prompt builder
- `app/config_manager/` - Dynamic config (YAML + DB merge)
- `app/clients/` - External API clients (PR proxy)
- `app/models/` - Pydantic domain models
- `app/db/` - SQLAlchemy models and session
- `app/api/` - FastAPI endpoints and schemas
- `config/` - YAML configs and Jinja2 prompt templates

### Config Hierarchy
```
Final Config = YAML (base) ← DB overrides (deep merge)
```
Runtime changes via `PUT /api/v1/config/*` endpoints.

## Testing
Tests use SQLite (aiosqlite) and mock LLM responses. Run `uv run pytest` from project root.
