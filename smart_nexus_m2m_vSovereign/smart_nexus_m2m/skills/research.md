# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ — Smart Nexus M2M
# Skill: Research (Lens Agent)

## Overview
The Lens agent gathers intelligence from GitHub, ArXiv, HuggingFace, and documentation sites.

## Core Capabilities

- Search GitHub repos by topic, stars, and recency
- Parse ArXiv RSS feeds for AI/ML papers
- Query HuggingFace Model Hub for new models
- Scrape documentation sites with aiohttp
- Extract structured data from markdown files
- Rank sources by relevance to Smart Nexus M2M domains
- Build knowledge graphs from research findings
- Generate research summaries with citations
- Track GitHub repository updates via polling
- Monitor HuggingFace leaderboards
- Parse OpenAI Cookbook and Anthropic docs
- Index LangChain changelog for new integrations
- Track Ollama model library updates
- Monitor arxiv cs.AI, cs.LG, cs.CL feeds
- Cross-reference discoveries against current skill index

## Research Domains
- Autonomous AI agents and multi-agent systems
- Local LLM inference and optimization
- RAG (Retrieval Augmented Generation)
- LLM orchestration frameworks (LangGraph, AutoGen, CrewAI)
- Vector databases (Qdrant, Weaviate, ChromaDB)
- Code generation and self-modification
- AI safety and alignment
- Edge AI and mobile inference
- Tool use and function calling
- Agent memory and long-term context

## Output Format
Research findings are stored in:
  data/discoveries/<source>_<date>.json

Summaries are written to:
  data/research_summaries/<topic>.md

## Integration
- Feeds high-relevance discoveries to EvolutionLoop
- Creates dev tasks for promising integrations
- Updates skill index with new capabilities found
