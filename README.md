# Network Design Agent — AI-Powered Network Automation Platform

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-blue?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/LangGraph-0.2+-green?logo=langchain&logoColor=white" alt="LangGraph">
  <img src="https://img.shields.io/badge/FastAPI-0.115+-teal?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/EVE--NG-Community-orange" alt="EVE-NG">
  <img src="https://img.shields.io/badge/License-MIT-yellow" alt="License">
</p>

<p align="center">
  <strong>Describe your network requirements in natural language — the AI Agent handles topology design, device deployment, config generation, config push, connectivity testing, and explanation report automatically.</strong>
</p>

---

## 📺 Overview

**Network Design Agent** is an intelligent network design platform built on a LangGraph multi-node state graph. Simply enter a natural language description (e.g., "two routers connected via Ethernet that can ping each other"), and the Agent will automatically complete the entire workflow:

1. Requirements Analysis → 2. Topology Design → 3. EVE-NG Lab Deployment → 4. Config Generation → 5. Config Push → 6. Connectivity Testing → 7. Auto-Fix on Failure → 8. Explanation Report

The entire process is displayed in real time via a Web UI with bilingual (Chinese/English) support.

<p align="center">
  <img src="docs/screenshots/main-ui.png" alt="Main UI Screenshot" width="90%">
</p>

> 💡 **Tip**: Save your web UI screenshots to the `docs/screenshots/` directory to replace the placeholder images above. Recommended screenshots:
> - `main-ui.png` — Main interface (before input)
> - `running.png` — Agent running (log stream)
> - `result-topology.png` — Topology visualization after completion
> - `result-config.png` — Device config panel
> - `result-report.png` — Explanation report

---

## ✨ Key Features

- 🤖 **End-to-End AI Automation**: From natural language requirements to a fully deployed network — no manual steps required
- 🔄 **8-Node LangGraph State Graph**: Analyze → Design → Deploy → Generate Config → Push Config → Test → Auto-Fix → Report
- 🧠 **Multi-LLM Support**: Ollama (local), OpenAI, DeepSeek, Azure OpenAI — works out of the box
- 🖥️ **Deep EVE-NG Integration**: Automatically creates labs, adds device nodes, configures links, and starts devices
- 📡 **Telnet Console Interaction**: Pushes configs and runs ping tests directly via Telnet console
- 🔧 **Auto-Fix on Failure**: When connectivity tests fail, the LLM automatically analyzes the issue and corrects configs (up to 3 retries)
- 📊 **Real-Time Progress Stream**: SSE-based live log stream + LLM token streaming
- 🌐 **Bilingual UI**: Interface and log messages support both Chinese and English
- 📝 **Auto-Generated Reports**: Complete Markdown network design explanation report
- 🔍 **Observability**: Optional Langfuse integration to trace every LLM call (prompt, response, tokens, latency)
- ⚡ **Smart Ollama Management**: Auto-starts Ollama, preloads models into VRAM, releases GPU on cancellation

---

## 🏗️ Architecture

```
User enters natural language requirement
         │
         ▼
┌──────────────────────────────────────────────────────────┐
│                   LangGraph State Graph                   │
│                                                          │
│  ┌───────────────┐  ┌───────────────┐  ┌──────────────┐ │
│  │ 1. Requirement │─▶│ 2. Topology   │─▶│ 3. EVE-NG    │ │
│  │    Analysis    │  │    Design     │  │    Lab Build  │ │
│  │    (LLM)      │  │    (LLM)      │  │    (API)     │ │
│  └───────────────┘  └───────────────┘  └──────┬───────┘ │
│                                               │         │
│  ┌───────────────┐  ┌───────────────┐  ┌──────▼───────┐ │
│  │ 6. Connecti-  │◀─│ 5. Config     │◀─│ 4. Config    │ │
│  │    vity Test  │  │    Push       │  │    Generation│ │
│  │    (Telnet)   │  │    (Telnet)   │  │    (LLM)    │ │
│  └──────┬────────┘  └───────────────┘  └──────────────┘ │
│         │                   ▲                            │
│    Pass │              Fix  │ (up to 3x)                 │
│         │           ┌──────┴────────┐                    │
│         │   Fail    │ 7. Auto-Fix   │                    │
│         ├──────────▶│    (LLM)      │                    │
│         │           └───────────────┘                    │
│         ▼                                                │
│  ┌───────────────┐                                       │
│  │ 8. Explanation │──▶ Done ✅                            │
│  │    Report     │                                       │
│  │    (LLM)      │                                       │
│  └───────────────┘                                       │
└──────────────────────────────────────────────────────────┘
         │
         ▼
  Web UI shows topology + device configs + test results + report
```

---

## 📸 Screenshots

| Main UI | Running |
|:-------:|:-------:|
| ![Main UI](docs/screenshots/main-ui.png) | ![Running](docs/screenshots/running.png) |

| Topology Visualization | Config Panel |
|:----------------------:|:------------:|
| ![Topology](docs/screenshots/result-topology.png) | ![Config](docs/screenshots/result-config.png) |

| Explanation Report |
|:------------------:|
| ![Report](docs/screenshots/result-report.png) |

> ⚠️ Please place actual screenshots in the `docs/screenshots/` directory.

---

## 🛠️ Tech Stack

| Category | Technology | Description |
|----------|-----------|-------------|
| **AI Framework** | LangGraph + LangChain | Multi-node state graph orchestration, LLM interaction |
| **LLM** | Ollama / OpenAI / DeepSeek / Azure | Multi-provider support, local-first |
| **Network Emulation** | EVE-NG Community | REST API for lab, device, and link management |
| **Console** | asyncio Telnet | Async Telnet for config push and ping tests |
| **Backend** | FastAPI + SSE | Async API + Server-Sent Events for real-time streaming |
| **Frontend** | HTML5 + Cytoscape.js + marked.js | Topology visualization + Markdown rendering |
| **Observability** | Langfuse (optional) | LLM call tracing and analytics |
| **Configuration** | python-dotenv + Pydantic | Environment variable-driven config |

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.10+**
- **EVE-NG Community Edition** (installed and network-accessible)
- **Ollama** (local LLM, recommended) or an OpenAI / DeepSeek API key
- Device images uploaded to EVE-NG (e.g., Cisco IOL `L3-ADVENTERPRISEK9-M-15.4-2T.bin`)

### 1. Clone the Repository

```bash
git clone https://github.com/cqdzluyang/network-design-agent.git
cd network-design-agent
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

```bash
cp .env.example .env    # Linux/macOS
copy .env.example .env  # Windows
```

Edit the `.env` file with your settings:

```dotenv
# LLM config (defaults to local Ollama)
LLM_PROVIDER=ollama
LLM_MODEL=qwen3:8b

# EVE-NG address and credentials (required)
EVENG_HOST=http://192.168.1.10
EVENG_USER=admin
EVENG_PASS=eve

# Langfuse observability (optional, skipped if keys are empty)
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=http://localhost:3000
```

### 4. Start the Server

```bash
uvicorn main:app --reload --port 8001
```

On startup, the application will automatically:
- ✅ Check EVE-NG connectivity (exits with error if unreachable)
- ✅ Start Ollama and preload the model into VRAM
- ✅ Pre-compile the LangGraph state graph

### 5. Open the Web UI

Open your browser and navigate to **[http://localhost:8001](http://localhost:8001)**, then enter your network requirement.

**Example inputs:**
- `Two routers connected via Ethernet that can ping each other`
- `Design a three-tier network with OSPF, 2 core routers and 4 access switches`
- `Create a simple point-to-point network with 2 routers using static IPs`

---

## 🔧 Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_PROVIDER` | `ollama` | LLM provider: `ollama` / `openai` / `deepseek` / `azure` |
| `LLM_MODEL` | `qwen3:8b` | Model name |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama API address |
| `OLLAMA_NUM_CTX` | `8192` | Ollama context window size |
| `OLLAMA_KEEP_ALIVE` | `30m` | How long the model stays loaded in VRAM |
| `OPENAI_API_KEY` | — | OpenAI API Key |
| `DEEPSEEK_API_KEY` | — | DeepSeek API Key |
| `AZURE_OPENAI_API_KEY` | — | Azure OpenAI API Key |
| `AZURE_OPENAI_ENDPOINT` | — | Azure OpenAI Endpoint |
| `EVENG_HOST` | `http://192.168.1.10` | EVE-NG server address (required) |
| `EVENG_USER` | `admin` | EVE-NG login username |
| `EVENG_PASS` | `eve` | EVE-NG login password |
| `LANGFUSE_PUBLIC_KEY` | — | Langfuse Public Key (optional) |
| `LANGFUSE_SECRET_KEY` | — | Langfuse Secret Key (optional) |
| `LANGFUSE_HOST` | `http://localhost:3000` | Langfuse server address |
| `LANGFUSE_ENABLED` | `true` | Enable/disable Langfuse |
| `MAX_FIX_RETRIES` | `3` | Max auto-fix retries after connectivity test failure |
| `NODE_START_TIMEOUT` | `120` | Timeout (seconds) waiting for EVE-NG nodes to start |

---

## 🔄 Switching LLM Providers

The project supports multiple LLM backends. Switch by editing `.env`:

```dotenv
# ── Ollama local model (default, free, recommend 8B+ models) ──
LLM_PROVIDER=ollama
LLM_MODEL=qwen3:8b

# ── OpenAI ──
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o
OPENAI_API_KEY=sk-xxx

# ── DeepSeek ──
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-chat
DEEPSEEK_API_KEY=sk-xxx

# ── Azure OpenAI ──
LLM_PROVIDER=azure
LLM_MODEL=gpt-4o
AZURE_OPENAI_API_KEY=xxx
AZURE_OPENAI_ENDPOINT=https://xxx.openai.azure.com/
```

---

## 🌟 Project Structure

```
network-design-agent/
├── main.py                        # FastAPI entry, SSE stream, Ollama/EVE-NG lifecycle
├── config.py                      # Centralized environment variable config
├── requirements.txt               # Python dependencies
├── .env.example                   # Environment variable template
│
├── graph/                         # LangGraph state graph
│   ├── state.py                   # AgentState TypedDict definition
│   ├── builder.py                 # StateGraph assembly + conditional routing
│   └── nodes/                     # 8 graph nodes
│       ├── analyze.py             # Round 1: Requirements analysis
│       ├── design.py              # Round 2: Topology + IP plan design
│       ├── build_eveng.py         # Round 3: EVE-NG lab deployment
│       ├── config_gen.py          # Round 4: Device CLI config generation
│       ├── config_push.py         # Round 5: Telnet config push
│       ├── tester.py              # Round 6: Telnet ping connectivity test
│       ├── fix.py                 # Round 7: LLM failure analysis + config fix
│       └── explainer.py           # Round 8: Markdown explanation report
│
├── eveng/                         # EVE-NG integration layer
│   ├── client.py                  # REST API wrapper (login, lab, nodes, links, start/stop)
│   ├── console.py                 # Async Telnet console (config push + ping test)
│   └── models.py                  # Pydantic data models (TopologyNode, NodeInfo, etc.)
│
├── llm/                           # LLM layer
│   ├── provider.py                # Multi-provider factory (Ollama/OpenAI/DeepSeek/Azure)
│   └── prompts/                   # Prompt templates
│       ├── analyze.txt            # Requirements analysis prompt
│       ├── design.txt             # Topology design prompt
│       ├── config_gen.txt         # Config generation prompt
│       ├── fix.txt                # Config fix prompt
│       └── explain.txt            # Explanation report prompt
│
├── observability/                 # Observability
│   └── langfuse_setup.py          # Langfuse integration
│
├── static/                        # Frontend static assets
│   ├── app.js                     # Main app logic (SSE, Cytoscape, i18n)
│   └── style.css                  # Dark theme styles
│
├── templates/                     # Jinja2 templates
│   └── index.html                 # Main page
│
└── docs/
    └── screenshots/               # UI screenshots
```

---

## 📡 API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Web UI main page |
| `POST` | `/run` | Start an Agent run, returns `run_id` |
| `GET` | `/stream/{run_id}` | SSE real-time log stream |
| `GET` | `/result/{run_id}` | Get final results (topology, configs, tests, report) |
| `POST` | `/cancel/{run_id}` | Cancel a running Agent (releases GPU) |
| `POST` | `/stop-lab/{run_id}` | Stop all EVE-NG devices in the lab |

---

## ⚠️ Important Notes

- **EVE-NG Images**: Device images (e.g., Cisco IOL) must be pre-uploaded to EVE-NG. The Agent automatically queries available templates.
- **Langfuse is Optional**: If keys are not configured, Langfuse is automatically skipped without affecting core functionality.
- **Network Reachability**: The application checks EVE-NG connectivity on startup and refuses to start if unreachable.
- **Ollama Auto-Management**: When using Ollama, the app automatically starts `ollama serve` and preloads the model — no manual steps needed.
- **Browser Compatibility**: Chrome / Edge / Firefox (latest versions recommended).
- **Concurrency**: The current implementation uses in-memory state storage. For production multi-instance deployments, replace with Redis.

---

## 🤝 Contributing

Contributions are welcome! Feel free to submit Issues and Pull Requests.

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

---

## 🔄 Changelog

### v1.0.0 (2025-03)

- 🎉 Initial release
- Full 8-node LangGraph state graph implementation
- EVE-NG REST API + Telnet console integration
- Multi-LLM provider support (Ollama / OpenAI / DeepSeek / Azure)
- Bilingual (Chinese/English) Web UI
- SSE real-time progress stream + LLM token streaming
- Auto-fix on connectivity test failure (up to 3 retries)
- Langfuse observability integration
- Auto-generated Markdown design reports
