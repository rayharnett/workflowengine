# ADK Workflow Engine

The ADK Workflow Engine orchestrates production-ready workflows that leverage Google's Agent Development Kit (ADK), streaming LLM providers, and configurable integrations to automate email, document, and data tasks.

## Table of contents
1. [Overview](#overview)
2. [Key features](#key-features)
3. [Quick start](#quick-start)
   - [Prerequisites](#prerequisites)
   - [Docker deployment (recommended)](#docker-deployment-recommended)
   - [Local development](#local-development)
   - [Running the engine](#running-the-engine)
4. [Workflows](#workflows)
5. [Configuration](#configuration)
   - [Environment variables](#environment-variables)
   - [Enhanced features](#enhanced-features)
6. [Architecture overview](#architecture-overview)
7. [Testing and verification](#testing-and-verification)
8. [Resources](#resources)
9. [Contributing](#contributing)

## Overview

The project provides a workflow orchestration layer on top of Google ADK that can load workflow definitions from MongoDB, route events between agents and tools, and emit streaming responses back to clients. It supports multi-agent execution, memory, authentication flows, content filtering, and integration nodes for email, data processing, and third-party tools.

## Key features

- **ADK-native execution**: Uses ADK `SequentialAgent`, `ParallelAgent`, `LoopAgent`, and agent transfer events to model workflows instead of hand-rolled sequencing logic.
- **Streaming and event processing**: The `StreamingManager` and `EventProcessor` merge streaming chunks, state deltas, artifact updates, and transfers into a single observable stream for clients (`docs/STREAMING.md`).
- **Callback hooks**: `CallbackManager` runs before/after model, tool, and agent callbacks to validate prompts, sanitize outputs, and log execution (`docs/CALLBACKS.md`).
- **Memory and authentication services**: Optional memory providers (in-memory or Vertex AI) and authentication flows keep workflows stateful while safeguarding credentials (`docs/MEMORY.md`, `docs/ADK_FEATURES.md#authentication-flows`).
- **Extensible node executors**: `src/workflow_engine/node_executors` implements integrations such as email polling/sending, custom JavaScript transforms, and LLM prompts.
- **Trigger and simulation helpers**: `TriggerManager` watches MongoDB triggers and `docs/SIMULATION_TRIGGER.md` documents how to exercise them locally.
- **Example workflows**: The `examples/` directory contains email, streaming, data-processing, conditional branching, and multi-agent definitions that showcase enhanced configurations.

## Quick start

### Prerequisites

- **Python 3.10+**: Used for local execution and dependency installation.
- **MongoDB**: Local or Atlas instance for storing workflow definitions, data collections, and artifacts.
- **LLM provider**: LM Studio (local) or cloud-compatible OpenAI/Gemini endpoint.
- **Docker Desktop** (optional but recommended): Simplifies running MongoDB, Mongo Express, and the engine together.

### Docker deployment (recommended)

1. Copy the template environment file and adjust secrets:
   ```bash
   cp .env.example .env
   ```
2. Edit `.env` with your MongoDB, LLM, and email credentials (`docs/ENVIRONMENT_VARIABLES.md`).
3. Start the stack:
   ```bash
   docker-compose up -d
   ```
4. Monitor the workflow-engine container:
   ```bash
   docker-compose logs -f workflow-engine
   ```
5. Stop and clean up:
   ```bash
   docker-compose down
   docker-compose down -v  # removes volumes
   ```

### Local development

1. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   .venv\\Scripts\\activate  # Windows
   source .venv/bin/activate  # Linux/macOS
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Ensure MongoDB and an LLM endpoint (e.g., LM Studio) are running.

### Running the engine

1. Start the worker:
   ```bash
   python -m src.workflow_engine
   ```
2. Watch for log output confirming MongoDB connection, workflow loading, and trigger monitoring.

## Workflows

- Import example workflows with `mongoimport --db hrassist --collection workflows --file examples/<workflow>.json` or use Mongo Express (`http://localhost:8081`).
- Each workflow defines a `configuration` block that can override global feature flags (`streaming_enabled`, `content_filtering_enabled`, `memory_enabled`, `authentication_required`) and demonstrate branching, streaming, and multi-agent behaviors (`examples/README.md`).
- Workflow definitions can reference environment variables with `${VARIABLE_NAME}` so you can inject secrets without committing them.
- Use `docs/SETUP_GUIDE.md` for step-by-step guidance on LM Studio, MongoDB setup, email configuration, and verification commands.

## Configuration

### Environment variables

- **MongoDB**: `MONGO_URI`, `MONGO_DATABASE`, `MONGO_COLLECTION`.
- **LLM**: `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_TEMPERATURE`, `LLM_MAX_TOKENS`.
- **Email**: `EMAIL_PASSWORD`, `SMTP_PASSWORD`.
- **Workday** (optional): `WORKDAY_USERNAME`, `WORKDAY_PASSWORD`.
- **Engine**: `LOG_LEVEL`, `MAX_CONCURRENT_WORKFLOWS`.
- **Enhanced**: `ENABLE_STREAMING`, `ENABLE_CONTENT_FILTERING`, `ENABLE_MEMORY`, `MEMORY_SERVICE_TYPE`, `ENABLE_AUTHENTICATION`, `CONTENT_FILTER_POLICY`, `CALLBACK_CONFIG`.

See `docs/ENVIRONMENT_VARIABLES.md` for required values, defaults, and security guidance.

### Enhanced features

- **Streaming**: `StreamingManager` emits partial chunks so frontends can render live progress. Enable via `ENABLE_STREAMING=true` or per-workflow config (`docs/STREAMING.md`).
- **Content filtering and callbacks**: `CallbackManager` enforces policies, sanitizes responses, and validates tool arguments before execution (`docs/CALLBACKS.md`).
- **Memory**: Toggle `ENABLE_MEMORY` and choose `MEMORY_SERVICE_TYPE` (`in_memory` for dev, `vertex_ai` for persistence) to persist context across workflow runs (`docs/MEMORY.md`).
- **Authentication**: Set `ENABLE_AUTHENTICATION=true` to let nodes request credentials through ADK's flows (`docs/ADK_FEATURES.md#authentication-flows`).
- **Trigger simulation**: `docs/SIMULATION_TRIGGER.md` explains how to fire triggers manually and observe the `TriggerManager`.

## Architecture overview

- **Entry point**: `src/workflow_engine/__main__.py` and `workflow_engine.py` bootstrap the engine, load workflows, and register callbacks.
- **WorkflowLoader**: Pulls definitions from MongoDB, applies environment variable substitution, and validates production workflows before handing them to the runner (`workflow_loader.py`).
- **FlowController & AgentFactory**: Translate workflow definitions into ADK agents and tools, while `workflow_agent_factory.py` builds hierarchical agent graphs.
- **TriggerManager**: Watches MongoDB trigger documents and schedules workflow executions when conditions are met.
- **EventProcessor**: Normalizes ADK events, surfaces state deltas, and feeds streaming chunks to the rest of the engine.
- **StreamingManager**: Wraps ADK async runners to emit chunks and handle final responses for streaming-enabled workflows.
- **CallbackManager, MemoryService, AuthManager**: Provide validation, persistence, and credential management across executions.
- **LLMFactory and Node Executors**: `llm_factory.py` selects the configured provider while executors in `node_executors/` execute email, transformation, and tool steps.

## Testing and verification

- `pytest tests/ -v`: Runs the full test suite.
- `python verify_main_entry_point.py` and `python verify_structure.py`: Ensure entry points and repository layout stay valid for CI.
- `python -m src.workflow_engine`: Starts the engine in foreground so you can eyeball logs.
- Use `docs/SETUP_GUIDE.md` to validate MongoDB, LM Studio, and email configuration (sample logs and `curl http://localhost:1234/v1/models` are included).

## Resources

- `docs/SETUP_GUIDE.md`: Setup, Docker, LM Studio, MongoDB, email, verification, and troubleshooting.
- `docs/ADK_FEATURES.md`: How ADK context, agents, events, and best practices are applied.
- `docs/STREAMING.md`, `docs/CALLBACKS.md`, `docs/MEMORY.md`: Deep dives on streaming, callbacks, and memory.
- `docs/ENVIRONMENT_VARIABLES.md`: Full list of configuration variables and example `.env`.
- `docs/SIMULATION_TRIGGER.md`: Trigger simulation instructions.
- `examples/README.md`: Narrative for each sample workflow and import guidance.
- `CONTRIBUTING.md`: Contribution workflow, PR checklist, and coding standards.

## Contributing

Please read `CONTRIBUTING.md` before opening issues or PRs. Keep `.env` files out of version control and follow the requested testing commands above before submitting changes.
