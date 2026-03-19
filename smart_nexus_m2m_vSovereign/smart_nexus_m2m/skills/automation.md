# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ — Smart Nexus M2M
# Skill: Automation (Flow Agent)

## Overview
The Flow agent builds and manages automated workflows via n8n, Temporal, and custom Python pipelines.

## Core Capabilities

- Build n8n workflows via REST API
- Export and import n8n workflow JSON backups
- Create Temporal workflow definitions in Python
- Implement MCP (Model Context Protocol) tool handlers
- Build webhook receivers for external triggers
- Create scheduled cron-style automation tasks
- Generate Ansible playbooks for remote node management
- Build AG-UI streaming event handlers
- Write Bash automation scripts for Ubuntu server
- Create Termux shortcut scripts for mobile automation
- Implement ADB command sequences for Android devices
- Build multi-step LangGraph automation flows
- Create Docker health check scripts
- Write log rotation and cleanup scripts
- Build backup automation for Qdrant, PostgreSQL, Gitea

## Automation Patterns
- Sense → Classify → Plan → Route → Execute → Verify → Store
- Event-driven: webhook → classify → dispatch → confirm
- Scheduled: cron → check → act → log → notify
- Self-healing: monitor → detect → repair → verify → continue

## Target Platforms
- Ubuntu 24.04 LTS (systemd, cron, Docker)
- Termux (cron via Termux:Boot, ADB bridge)
- Cross-platform (Python asyncio, shell-agnostic scripts)

## Output Format
Workflows saved to:
  generated/flow/<task_id>_<name>.json   (n8n/Temporal)
  generated/scripts/<task_id>_<name>.sh  (shell)
  generated/ansible/<task_id>_<name>.yml (Ansible)
