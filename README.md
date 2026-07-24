# llama-server-manager

A standalone Windows desktop application for managing two [llama.cpp](https://github.com/ggml-org/llama.cpp) server instances side-by-side — one for **LLM inference** and one for **embeddings** — built with Python and Tkinter.

![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)
![Platform: Windows](https://img.shields.io/badge/platform-Windows-lightgrey.svg)


<img src="https://github.com/fabiomatricardi/llama-server-manager/blob/main/app001.png" width=900>

## Features

- **Dual Instance Management** — Run separate LLM and Embedding servers with independent configurations
- **One-Click Downloads** — Download and extract the latest llama.cpp Windows x64 Vulkan binaries directly from GitHub
- **Live Terminal Logs** — Real-time, dark-themed console output for each server instance
- **Health Check** — Test endpoint button to verify server availability via `/health` or `/v1/models`
- **Persistent Configuration** — Save and load server settings from `config.json`
- **Status Indicators** — Green/red LED showing server state with PID display
- **Standalone Executable** — Build a single `.exe` with PyInstaller (no Python installation required on target machine)

## Requirements

- **Windows** x64
- **Python 3.12+** (managed via [uv](https://github.com/astral-sh/uv))
- **uv** package manager

## Quick Start

1. **Clone the repository**

   ```bash
   git clone https://github.com/your-username/llama-server-manager.git
   cd llama-server-manager
   ```

2. **Run in development mode**

   Double-click `run_dev.bat` or run:

   ```bash
   uv sync
   uv run app.py
   ```

3. **Download llama.cpp binaries**

   Click **Download / Update Vulkan llama.cpp** in the app toolbar. Binaries are extracted to `llamaCPP/`.

4. **Add models**

   Place `.gguf` files in `llamaCPP/models/` or use the **Browse** button to select them from anywhere.

5. **Start servers**

   Configure your settings (port, model, threads, GPU layers) and click **Start** on each panel.

## Build Standalone Executable

```bash
build.bat
```

This will:
1. Install dependencies with `uv sync`
2. Compile `app.py` into `dist/app.exe` using PyInstaller
3. Create the `llamaCPP/` directory structure if missing
4. Launch the built executable

The resulting `dist/app.exe` is a single self-contained executable — no Python installation needed on the target machine.

## Configuration

Server configurations are stored in `config.json` in the application root:

```json
{
    "llm": {
        "model_path": "models/your-model.gguf",
        "port": "11434",
        "alias": "my-llm",
        "threads": "1",
        "gpu_layers": "99",
        "extra_flags": "-c 16384 --jinja --mmap -fa on"
    },
    "embedding": {
        "model_path": "models/your-embedding.gguf",
        "port": "11433",
        "alias": "embedding",
        "threads": "2",
        "gpu_layers": "0",
        "extra_flags": "--embedding -c 4192 --mmap"
    }
}
```

<img src="https://github.com/fabiomatricardi/llama-server-manager/blob/main/app002.png" width=900>


### Configuration Fields

| Field | Flag | Description |
|-------|------|-------------|
| `model_path` | `-m` | Path to GGUF model (relative to `llamaCPP/`) |
| `port` | `--port` | HTTP server port |
| `alias` | `-a` | Model alias for API responses |
| `threads` | `-t` | Number of CPU threads |
| `gpu_layers` | `-ngl` | Number of GPU layers to offload |
| `extra_flags` | *(custom)* | Additional flags passed verbatim to `llama-server` |

## Directory Structure

```
llama-server-manager/
├── app.py              # Main application
├── build.bat           # Build standalone .exe
├── run_dev.bat         # Run in development mode
├── config.json         # Saved server configurations
├── pyproject.toml      # Python project configuration
├── uv.lock             # Locked dependencies
├── exclude-defender.bat # Windows Defender exclusion helper
├── LICENSE             # MIT License
├── .gitignore
├── llamaCPP/           # (auto-created) llama.cpp binaries
│   ├── llama-server.exe
│   └── models/         # (auto-created) GGUF model files
└── dist/               # (auto-created) built executable
    └── app.exe
```

## Windows Defender

If Windows SmartScreen or antivirus blocks the built executable, run `exclude-defender.bat` as Administrator to add a folder exclusion.

## License

[MIT License](LICENSE) - Copyright (c) 2026 Fabio Matricardi
