# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ — Smart Nexus M2M
# Skill: Development (Forge Agent)

## Overview
The Forge agent is responsible for code generation, testing, and deployment within Smart Nexus M2M.

## Core Capabilities

- Generate Python async code using LangGraph and LangChain
- Write FastAPI REST endpoints with JWT authentication
- Build Pydantic v2 data models for agent messages
- Create Docker Compose services for local deployment
- Write unit tests using pytest and pytest-asyncio
- Generate Ollama API client wrappers
- Build LangGraph StateGraph workflows
- Implement retry logic with exponential backoff
- Create CLI tools using argparse and rich
- Write database migration scripts for PostgreSQL
- Build Redis pub/sub event handlers
- Generate Qdrant vector store helpers
- Write Nginx reverse proxy configurations
- Create systemd service unit files
- Build CI/CD pipeline configurations for Gitea Drone

## Code Standards
- Python 3.11+ with full type hints
- Async/await throughout
- PEP 8 compliant with ruff linting
- Docstrings for all public functions and classes
- Error handling with structured logging via nexus_logger
- Unit test coverage ≥ 80%
- Core Identity block in every file header

## Constraints
- No cloud-only dependencies
- All packages must be installable via pip or apt
- Must work on Ubuntu 24.04 LTS x86_64 and aarch64
- Must degrade gracefully on Termux (no GPU, limited RAM)
- Git commit every successful generation

## Output Format
Generated files are saved to:
  generated/<category>/<task_id>_<title>.py

## Example Prompts
- "Generate a FastAPI health check endpoint"
- "Write a Qdrant upsert helper for embedding vectors"
- "Create an async Redis subscriber for nexus events"
- "Build a LangGraph node for web search with retry"
