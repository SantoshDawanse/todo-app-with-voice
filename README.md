# 🎤 AI Todo List - Voice & Text API

A voice and text-enabled todo list API built with FastAPI, LangGraph, and FastRTC. Manage your tasks naturally through voice commands or text messages with AI-powered assistance.

## ✨ Features

- 🎯 **Smart Todo Management**: AI understands natural language for adding, updating, and organizing tasks
- 🎤 **Voice Input**: Speech-to-text with Whisper
- 🔊 **Voice Output**: Text-to-speech with Kokoro TTS
- 🌐 **FastRTC**: Real-time peer-to-peer voice communication
- 🧠 **Memory System**: Persistent user profiles, todos, and preferences

## 🚀 Quick Start

### 1. Install Dependencies

```bash
make setup
```

### 2. Configure

Add your OpenAI API key to `.env`:

```env
OPENAI_API_KEY=your_api_key_here
```

### 3. Run the Server

```bash
make run
```

The server starts at http://localhost:8000

- 📚 **API Docs**: http://localhost:8000/docs
- 🖥️ **Web Client**: http://localhost:8000
- 🌐 **FastRTC Test**: http://localhost:8000/fastrtc
- 🔍 **Health**: http://localhost:8000/health

## 🎯 Usage Examples

### Text API

```python
import requests

response = requests.post("http://localhost:8000/api/message", json={
    "message": "Add a todo to buy groceries tomorrow at 5pm",
    "user_id": "john"
})
print(response.json()["response"])
```

### Voice API

```python
# Upload voice recording (returns transcription + AI response + TTS audio URL)
with open("recording.wav", "rb") as f:
    response = requests.post(
        "http://localhost:8000/api/voice/transcribe",
        files={"audio": f},
        data={"user_id": "john"}
    )
    print(response.json())  # Includes audio_url for TTS response
```

### FastRTC Real-time Voice

Open http://localhost:8000/fastrtc for continuous real-time voice conversation with automatic TTS responses.

## 📁 Project Structure

```
todoai/
├── api.py               # FastAPI application
├── memory_agent.py      # LangGraph AI agent
├── voice_handler.py     # Voice processing (Whisper + Kokoro)
├── fastrtc_handler.py   # FastRTC real-time voice
├── configuration.py     # Config management
├── text_cli.py         # Text CLI
├── voice_cli.py        # Voice CLI
├── requirements.txt     # Python dependencies
├── Makefile            # Build commands
├── web/                # Frontend
└── models/             # ML models (Whisper, Kokoro, etc.)
```

## 🔧 API Endpoints

### Core
- `POST /api/message` - Send text message
- `GET /api/todos` - Get todos
- `GET /api/profile` - Get user profile

### Voice
- `POST /api/voice/transcribe` - Transcribe audio + get AI response + TTS audio
- `POST /api/voice/speak` - Generate speech from text

### FastRTC
- `POST /api/fastrtc/offer` - Handle FastRTC offer
- `GET /api/fastrtc/connections` - List connections

## 📋 Available Commands

```bash
make setup      # Complete setup (venv, deps, models)
make run        # Run API server
make run-dev    # Run with auto-reload
make health     # Check API health
make info       # Show project info
```

## 🛠️ Technology Stack

- **Backend**: FastAPI, LangGraph, OpenAI GPT-4
- **Voice**: Whisper Large-v3 (STT), Kokoro-82M (TTS)
- **Real-time**: FastRTC
- **Frontend**: Vanilla JavaScript, HTML5, CSS3

## 📖 Documentation

See [`DOCS.md`](DOCS.md) for complete system architecture, data flows, and deployment guides.

**API Docs**: http://localhost:8000/docs (when server running)

## 🙏 Acknowledgments

- FastAPI - Web framework
- LangGraph - AI agent orchestration
- OpenAI Whisper - Speech recognition
- Kokoro TTS - Text-to-speech
- FastRTC - Real-time voice communication

---

Made with ❤️ using FastAPI, LangGraph, and FastRTC
