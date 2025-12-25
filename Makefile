.PHONY: help install install-dev setup run run-dev test test-api test-fastrtc test-all clean clean-all venv check-env download-models serve-client

# Python interpreter
PYTHON := python3
PWD := $(shell pwd)
VENV := $(PWD)/venv
BIN := $(VENV)/bin
PIP := $(BIN)/pip

# Colors for output
GREEN := \033[0;32m
YELLOW := \033[0;33m
RED := \033[0;31m
NC := \033[0m # No Color

# Default target
.DEFAULT_GOAL := help

help: ## Show this help message
	@echo "$(GREEN)AI Todo List API - Makefile Commands$(NC)"
	@echo "======================================"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "$(GREEN)%-20s$(NC) %s\n", $$1, $$2}'
	@echo ""

venv: ## Create virtual environment
	@echo "$(YELLOW)Creating virtual environment...$(NC)"
	$(PYTHON) -m venv $(VENV)
	@echo "$(GREEN)✓ Virtual environment created$(NC)"

install: venv ## Install production dependencies
	@echo "$(YELLOW)Installing dependencies...$(NC)"
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	@echo "$(GREEN)✓ Dependencies installed$(NC)"

install-dev: venv ## Install development dependencies
	@echo "$(YELLOW)Installing development dependencies...$(NC)"
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	$(PIP) install pytest pytest-asyncio httpx black flake8 mypy
	@echo "$(GREEN)✓ Development dependencies installed$(NC)"

setup: install check-env download-models ## Complete setup (install + env + models)
	@echo "$(GREEN)✓ Setup complete!$(NC)"
	@echo ""
	@echo "$(YELLOW)Next steps:$(NC)"
	@echo "  1. Add your OpenAI API key to .env"
	@echo "  2. Run: make run"
	@echo ""

check-env: ## Check if .env file exists and create template if not
	@if [ ! -f .env ]; then \
		echo "$(YELLOW)Creating .env template...$(NC)"; \
		echo "# OpenAI API Key (required for the AI agent)" > .env; \
		echo "OPENAI_API_KEY=your_openai_api_key_here" >> .env; \
		echo "" >> .env; \
		echo "# Optional: Server Configuration" >> .env; \
		echo "HOST=0.0.0.0" >> .env; \
		echo "PORT=8000" >> .env; \
		echo "$(GREEN)✓ Created .env template$(NC)"; \
		echo "$(RED)⚠️  Please add your OpenAI API key to .env$(NC)"; \
	else \
		echo "$(GREEN)✓ .env file exists$(NC)"; \
	fi

download-models: ## Download TTS models if not present
	@echo "$(YELLOW)Checking TTS models...$(NC)"
	@mkdir -p models
	@if [ ! -f models/kokoro.onnx ]; then \
		echo "$(YELLOW)Downloading kokoro.onnx...$(NC)"; \
		curl -L https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx -o models/kokoro.onnx; \
		echo "$(GREEN)✓ Downloaded kokoro.onnx$(NC)"; \
	else \
		echo "$(GREEN)✓ kokoro.onnx exists$(NC)"; \
	fi
	@if [ ! -f models/voices.bin ]; then \
		echo "$(YELLOW)Downloading voices.bin...$(NC)"; \
		curl -L https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin -o models/voices.bin; \
		echo "$(GREEN)✓ Downloaded voices.bin$(NC)"; \
	else \
		echo "$(GREEN)✓ voices.bin exists$(NC)"; \
	fi

run: ## Run the API server
	@echo "$(GREEN)🚀 Starting AI Todo List API Server...$(NC)"
	@echo ""
	@if [ ! -d "$(VENV)" ]; then \
		echo "$(RED)❌ Virtual environment not found!$(NC)"; \
		echo "$(YELLOW)Run: make install$(NC)"; \
		exit 1; \
	fi
	@echo "$(YELLOW)Server starting at http://localhost:8000$(NC)"
	@echo "$(YELLOW)Documentation: http://localhost:8000/docs$(NC)"
	@echo "$(YELLOW)FastRTC Test: http://localhost:8000/fastrtc$(NC)"
	@echo ""
	@echo "$(YELLOW)Press Ctrl+C to stop$(NC)"
	@echo ""
	$(BIN)/python api.py

run-dev: ## Run the API server with auto-reload
	@echo "$(GREEN)🚀 Starting API Server (Development Mode)...$(NC)"
	@echo ""
	$(BIN)/uvicorn api:app --reload --host 0.0.0.0 --port 8000

run-text-cli: ## Run the text-based CLI
	@echo "$(GREEN)🚀 Starting Text CLI...$(NC)"
	@echo ""
	$(BIN)/python text_cli.py

run-voice-cli: ## Run the voice-enabled CLI
	@echo "$(GREEN)🎤 Starting Voice CLI...$(NC)"
	@echo ""
	$(BIN)/python voice_cli.py

serve-client: ## Open the web interface in browser (requires server running)
	@echo "$(GREEN)Opening web interface...$(NC)"
	@open http://localhost:8000 || xdg-open http://localhost:8000 || echo "Please open http://localhost:8000 in your browser"

open: serve-client ## Alias for serve-client

test: ## Run all tests
	@echo "$(YELLOW)Running tests...$(NC)"
	$(BIN)/pytest tests/ -v

test-api: ## Test the API with the test client
	@echo "$(GREEN)Testing API endpoints...$(NC)"
	@echo ""
	$(BIN)/python test_api_client.py

test-api-interactive: ## Run API test client in interactive mode
	@echo "$(GREEN)Starting interactive API test client...$(NC)"
	@echo ""
	$(BIN)/python test_api_client.py interactive

test-fastrtc: ## Test FastRTC implementation
	@echo "$(GREEN)Testing FastRTC implementation...$(NC)"
	@echo ""
	$(BIN)/python test_fastrtc.py

test-all: test test-api test-fastrtc ## Run all tests (unit, API, and FastRTC)
	@echo "$(GREEN)✓ All tests complete$(NC)"

format: ## Format code with black
	@echo "$(YELLOW)Formatting code...$(NC)"
	$(BIN)/black *.py
	@echo "$(GREEN)✓ Code formatted$(NC)"

lint: ## Lint code with flake8
	@echo "$(YELLOW)Linting code...$(NC)"
	$(BIN)/flake8 *.py --max-line-length=120 --ignore=E203,W503
	@echo "$(GREEN)✓ Linting complete$(NC)"

clean: ## Clean temporary files and caches
	@echo "$(YELLOW)Cleaning temporary files...$(NC)"
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	@find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@find . -type f -name "*.pyo" -delete 2>/dev/null || true
	@find . -type f -name ".DS_Store" -delete 2>/dev/null || true
	@rm -rf .pytest_cache 2>/dev/null || true
	@rm -rf .mypy_cache 2>/dev/null || true
	@rm -f output_speech.wav 2>/dev/null || true
	@echo "$(GREEN)✓ Cleaned temporary files$(NC)"

clean-recordings: ## Clean recorded audio files
	@echo "$(YELLOW)Cleaning recordings...$(NC)"
	@rm -rf recordings/*.wav 2>/dev/null || true
	@echo "$(GREEN)✓ Cleaned recordings$(NC)"

clean-all: clean clean-recordings ## Clean everything including venv and models
	@echo "$(YELLOW)Cleaning everything...$(NC)"
	@rm -rf $(VENV) 2>/dev/null || true
	@rm -f models/kokoro.onnx models/voices.bin 2>/dev/null || true
	@echo "$(GREEN)✓ Cleaned everything$(NC)"

logs: ## Show recent logs (if any)
	@echo "$(YELLOW)Recent logs:$(NC)"
	@ls -lt logs/ 2>/dev/null | head -10 || echo "No logs found"

health: ## Check API health (requires server running)
	@echo "$(YELLOW)Checking API health...$(NC)"
	@curl -s http://localhost:8000/health | python3 -m json.tool || echo "$(RED)Server not running or not accessible$(NC)"

info: ## Show project information
	@echo "$(GREEN)AI Todo List API - Project Info$(NC)"
	@echo "================================"
	@echo ""
	@echo "$(YELLOW)Python Version:$(NC)"
	@$(PYTHON) --version
	@echo ""
	@echo "$(YELLOW)Virtual Environment:$(NC)"
	@if [ -d "$(VENV)" ]; then \
		echo "$(GREEN)✓ Exists at $(VENV)$(NC)"; \
		echo "Python: $$($(BIN)/python --version 2>&1)"; \
	else \
		echo "$(RED)✗ Not found$(NC)"; \
	fi
	@echo ""
	@echo "$(YELLOW)Environment File:$(NC)"
	@if [ -f .env ]; then \
		echo "$(GREEN)✓ Exists$(NC)"; \
	else \
		echo "$(RED)✗ Not found$(NC)"; \
	fi
	@echo ""
	@echo "$(YELLOW)TTS Models:$(NC)"
	@if [ -f models/kokoro.onnx ]; then \
		echo "$(GREEN)✓ models/kokoro.onnx ($$(($(shell stat -f%z models/kokoro.onnx 2>/dev/null || stat -c%s models/kokoro.onnx 2>/dev/null || echo 0) / 1024 / 1024)) MB)$(NC)"; \
	else \
		echo "$(RED)✗ models/kokoro.onnx not found$(NC)"; \
	fi
	@if [ -f models/voices.bin ]; then \
		echo "$(GREEN)✓ models/voices.bin ($$(($(shell stat -f%z models/voices.bin 2>/dev/null || stat -c%s models/voices.bin 2>/dev/null || echo 0) / 1024 / 1024)) MB)$(NC)"; \
	else \
		echo "$(RED)✗ models/voices.bin not found$(NC)"; \
	fi
	@echo ""
	@echo "$(YELLOW)Recordings:$(NC)"
	@if [ -d recordings ]; then \
		echo "$(GREEN)✓ Directory exists ($$( ls recordings/*.wav 2>/dev/null | wc -l | tr -d ' ') files)$(NC)"; \
	else \
		echo "$(YELLOW)No recordings directory$(NC)"; \
	fi
	@echo ""

upgrade: ## Upgrade all dependencies
	@echo "$(YELLOW)Upgrading dependencies...$(NC)"
	$(PIP) install --upgrade pip
	$(PIP) install --upgrade -r requirements.txt
	@echo "$(GREEN)✓ Dependencies upgraded$(NC)"

freeze: ## Freeze current dependencies to requirements.txt
	@echo "$(YELLOW)Freezing dependencies...$(NC)"
	$(BIN)/pip freeze > requirements-frozen.txt
	@echo "$(GREEN)✓ Dependencies frozen to requirements-frozen.txt$(NC)"

docs: ## Open API documentation in browser (requires server running)
	@echo "$(GREEN)Opening API documentation...$(NC)"
	@open http://localhost:8000/docs || xdg-open http://localhost:8000/docs || echo "Please open http://localhost:8000/docs in your browser"

watch: ## Watch for file changes and restart server (requires entr)
	@echo "$(YELLOW)Watching for changes...$(NC)"
	@find . -name "*.py" | entr -r make run-dev

# Quick start for first-time users
quickstart: ## Complete quickstart (setup + run)
	@echo "$(GREEN)🚀 Quick Start Setup$(NC)"
	@echo "===================="
	@echo ""
	@make setup
	@echo ""
	@echo "$(GREEN)Setup complete! Starting server...$(NC)"
	@echo ""
	@make run

