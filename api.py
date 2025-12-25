"""
FastAPI + FastRTC API for Voice and Text-Enabled Todo App
Supports both REST endpoints for text and FastRTC for real-time voice interaction.
"""

import os
import uuid
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from langchain_core.messages import HumanMessage
from langgraph.store.memory import InMemoryStore
from langgraph.checkpoint.memory import MemorySaver

from memory_agent import builder
from voice_handler import SpeechToText, TextToSpeech

# Try to import FastRTC handler
try:
    from fastrtc_handler import fastrtc_manager, FASTRTC_AVAILABLE, fastrtc_stream
except ImportError:
    FASTRTC_AVAILABLE = False
    fastrtc_manager = None
    fastrtc_stream = None
    print("Warning: FastRTC not available. Install with: pip install fastrtc")


# Lifespan event handler (replaces deprecated on_event)
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events"""
    # Startup
    print("\n" + "="*60)
    print("🚀 Starting AI Todo List API...")
    print("="*60)
    print("📝 Text API: Ready")
    
    # Try to initialize voice engines
    try:
        get_voice_engines()
        print("🎤 Voice API: Ready")
    except Exception as e:
        print(f"⚠️  Voice API: Disabled ({e})")
    
    # Check FastRTC availability
    if FASTRTC_AVAILABLE:
        print("🌐 FastRTC: Ready (real-time voice with TTS)")
    else:
        print("⚠️  FastRTC: Disabled (install fastrtc)")
    
    # Clean up old audio files
    cleanup_old_audio_files()
    
    print("="*60)
    print("✅ API Server Ready!")
    print("🌐 Web Interface: http://localhost:8000")
    print("📚 Documentation: http://localhost:8000/docs")
    print("🔍 Health Check: http://localhost:8000/health")
    print("="*60 + "\n")
    
    yield  # App runs here
    
    # Shutdown
    print("\n👋 Shutting down AI Todo List API...")
    
    # FastRTC Stream cleanup happens automatically
    print("✅ Shutdown complete\n")


# Initialize FastAPI app
app = FastAPI(
    title="AI Todo List API",
    description="Voice and text-enabled todo list with AI assistance",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for web frontend
web_path = Path(__file__).parent / "web"
if web_path.exists():
    app.mount("/static", StaticFiles(directory=str(web_path)), name="static")

# Mount audio responses directory
audio_path = Path(__file__).parent / "audio_responses"
audio_path.mkdir(exist_ok=True)
app.mount("/audio", StaticFiles(directory=str(audio_path)), name="audio")

# Initialize and mount FastRTC Stream
if FASTRTC_AVAILABLE and fastrtc_manager:
    try:
        print("[FastRTC] Initializing stream with voice assistant...")
        
        # Create transcription callback
        async def on_transcription(text: str) -> str:
            """Handle transcribed text from voice and return AI response"""
            print(f"[FastRTC] 🎤 User said: {text}")
            
            # Get or create session for default user
            session = get_or_create_session("default-user")
            thread_id = session["thread_id"]
            
            # Send to agent
            response = send_message_to_agent(
                message=text,
                user_id="default-user",
                thread_id=thread_id
            )
            
            print(f"[FastRTC] 🤖 Assistant replied: {response}")
            return response
        
        # Create FastRTC stream with startup message
        fastrtc_stream = fastrtc_manager.create_stream(
            on_transcription=on_transcription,
            startup_message="Hello! I'm your AI todo assistant. How can I help you today?",
            voice="af_sarah",  # Use Sarah voice
            speed=1.0,  # Normal speed
            can_interrupt=True,  # Allow interruptions
            stt_model_name="moonshine/base"  # Use base STT model for better accuracy
        )
        
        # Mount the stream to FastAPI app
        # This automatically creates the WebRTC endpoints
        fastrtc_stream.mount(app)
        
        print("[FastRTC] ✅ Stream created and mounted on FastAPI app")
        print("[FastRTC] 📡 WebRTC endpoints are now available")
        
        # Debug: Print all registered routes
        print("[FastRTC] Registered routes:")
        for route in app.routes:
            if hasattr(route, 'path'):
                route_path = str(route.path)
                # Show routes related to stream/webrtc
                if any(keyword in route_path.lower() for keyword in ['stream', 'webrtc', 'offer', 'answer']):
                    methods = ','.join(route.methods) if hasattr(route, 'methods') else 'N/A'
                    print(f"  - {route_path} [{methods}]")
    
    except Exception as e:
        print(f"[FastRTC] ❌ Failed to initialize: {e}")
        import traceback
        traceback.print_exc()
        print("[FastRTC] ⚠️  Voice streaming will not be available")

# Global store for user sessions and memory
user_sessions: Dict[str, Dict[str, Any]] = {}
global_store = InMemoryStore()

# Initialize voice components (lazy loading)
stt_engine: Optional[SpeechToText] = None
tts_engine: Optional[TextToSpeech] = None


# ============================================================================
# Pydantic Models
# ============================================================================

class UserSession(BaseModel):
    """User session information"""
    user_id: str = Field(description="Unique user identifier")
    thread_id: str = Field(description="Conversation thread ID")
    created_at: datetime = Field(default_factory=datetime.now)


class MessageRequest(BaseModel):
    """Request model for sending text messages"""
    message: str = Field(description="User's message text")
    user_id: str = Field(default="default-user", description="User identifier")
    thread_id: Optional[str] = Field(None, description="Thread ID for conversation continuity")


class MessageResponse(BaseModel):
    """Response model for text messages"""
    response: str = Field(description="AI assistant's response")
    user_id: str = Field(description="User identifier")
    thread_id: str = Field(description="Conversation thread ID")
    timestamp: datetime = Field(default_factory=datetime.now)


class TodoItem(BaseModel):
    """Todo item model"""
    id: str = Field(description="Unique todo identifier")
    task: str = Field(description="Task description")
    time_to_complete: Optional[int] = Field(None, description="Estimated minutes to complete")
    deadline: Optional[datetime] = Field(None, description="Task deadline")
    solutions: List[str] = Field(default_factory=list, description="Potential solutions")
    status: str = Field(default="not started", description="Task status")


class TodoListResponse(BaseModel):
    """Response model for todo list"""
    user_id: str
    todos: List[Dict[str, Any]]
    count: int


class VoiceTranscriptionResponse(BaseModel):
    """Response for voice transcription"""
    transcription: str
    response: str
    user_id: str
    thread_id: str
    audio_url: Optional[str] = Field(None, description="URL to audio response (if TTS enabled)")
    timestamp: datetime = Field(default_factory=datetime.now)


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    voice_enabled: bool
    stt_available: bool
    tts_available: bool
    fastrtc_available: bool
    timestamp: datetime = Field(default_factory=datetime.now)


class FastRTCOfferRequest(BaseModel):
    """Request model for FastRTC offer"""
    user_id: str = Field(description="User identifier")
    sdp: str = Field(description="SDP offer")
    type: str = Field(description="SDP type (offer/answer)")


class FastRTCAnswerResponse(BaseModel):
    """Response model for FastRTC answer"""
    connection_id: str = Field(description="Connection identifier")
    sdp: str = Field(description="SDP answer")
    type: str = Field(description="SDP type")


# ============================================================================
# Helper Functions
# ============================================================================

def get_or_create_session(user_id: str, thread_id: Optional[str] = None) -> Dict[str, Any]:
    """Get existing session or create a new one"""
    if user_id not in user_sessions:
        user_sessions[user_id] = {
            "user_id": user_id,
            "thread_id": thread_id or str(uuid.uuid4()),
            "created_at": datetime.now(),
            "store": global_store
        }
    elif thread_id and user_sessions[user_id]["thread_id"] != thread_id:
        # Update thread_id if provided and different
        user_sessions[user_id]["thread_id"] = thread_id
    
    return user_sessions[user_id]


def send_message_to_agent(message: str, user_id: str, thread_id: str) -> str:
    """Send a message to the LangGraph agent and get response"""
    # Get or create session
    session = get_or_create_session(user_id, thread_id)
    
    # Compile graph with store
    compiled_graph = builder.compile(
        checkpointer=MemorySaver(),
        store=session["store"]
    )
    
    # Configure the agent
    config = {
        "configurable": {
            "thread_id": session["thread_id"],
            "user_id": user_id,
        }
    }
    
    # Send message to agent
    response = compiled_graph.invoke(
        {"messages": [HumanMessage(content=message)]},
        config=config,
    )
    
    # Extract the last message from the agent
    if response and "messages" in response:
        last_message = response["messages"][-1]
        if hasattr(last_message, 'content'):
            return last_message.content
        return str(last_message)
    
    return "I didn't get a response from the agent."


def get_voice_engines():
    """Lazy-load voice engines"""
    global stt_engine, tts_engine
    
    if stt_engine is None:
        try:
            stt_engine = SpeechToText()
        except Exception as e:
            print(f"Warning: Could not load STT engine: {e}")
    
    if tts_engine is None:
        try:
            tts_engine = TextToSpeech()
        except Exception as e:
            print(f"Warning: Could not load TTS engine: {e}")
    
    return stt_engine, tts_engine


def cleanup_old_audio_files(max_age_minutes: int = 30):
    """Remove audio response files older than max_age_minutes"""
    try:
        audio_dir = Path(__file__).parent / "audio_responses"
        if not audio_dir.exists():
            return
        
        import time
        current_time = time.time()
        max_age_seconds = max_age_minutes * 60
        
        for audio_file in audio_dir.glob("response_*.wav"):
            file_age = current_time - audio_file.stat().st_mtime
            if file_age > max_age_seconds:
                try:
                    audio_file.unlink()
                    print(f"Cleaned up old audio file: {audio_file.name}")
                except Exception as e:
                    print(f"Error removing {audio_file.name}: {e}")
    except Exception as e:
        print(f"Error during audio cleanup: {e}")


# ============================================================================
# API Endpoints
# ============================================================================

@app.get("/")
async def root():
    """Serve the web frontend"""
    web_index = Path(__file__).parent / "web" / "index.html"
    if web_index.exists():
        return FileResponse(web_index)
    else:
        return {
            "message": "AI Todo List API",
            "version": "1.0.0",
            "web": "/",
            "docs": "/docs",
            "health": "/health"
        }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    stt, tts = get_voice_engines()
    
    return HealthResponse(
        status="healthy",
        voice_enabled=stt is not None and tts is not None,
        stt_available=stt is not None,
        tts_available=tts is not None,
        fastrtc_available=FASTRTC_AVAILABLE
    )


@app.post("/api/message", response_model=MessageResponse)
async def send_message(request: MessageRequest):
    """
    Send a text message to the AI assistant.
    
    The assistant can help you:
    - Add, update, and manage todos
    - View your todo list
    - Mark tasks as complete
    - Get reminders and suggestions
    """
    try:
        # Get or create thread_id
        thread_id = request.thread_id or str(uuid.uuid4())
        
        # Send message to agent
        response = send_message_to_agent(
            message=request.message,
            user_id=request.user_id,
            thread_id=thread_id
        )
        
        return MessageResponse(
            response=response,
            user_id=request.user_id,
            thread_id=thread_id
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing message: {str(e)}")


@app.post("/api/voice/transcribe", response_model=VoiceTranscriptionResponse)
async def transcribe_voice(
    audio: UploadFile = File(...),
    user_id: str = "default-user",
    thread_id: Optional[str] = None,
    enable_tts: bool = True
):
    """
    Transcribe voice audio and send to AI assistant.
    
    Upload an audio file (WAV, MP3, etc.) and get:
    1. Transcription of the audio
    2. AI assistant's response to the transcription
    3. (Optional) Audio file of the response (TTS)
    
    Args:
        audio: Audio file to transcribe
        user_id: User identifier
        thread_id: Conversation thread ID
        enable_tts: If True, generates audio response for voice mode
    """
    try:
        # Load voice engines
        stt, tts = get_voice_engines()
        if stt is None:
            raise HTTPException(status_code=503, detail="Speech-to-text service not available")
        
        # Save uploaded audio to temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as temp_audio:
            content = await audio.read()
            temp_audio.write(content)
            temp_path = temp_audio.name
        
        try:
            # Transcribe audio
            transcription = stt.transcribe(temp_path)
            
            if not transcription:
                raise HTTPException(status_code=400, detail="Could not transcribe audio. Please try again.")
            
            # Get thread_id
            thread_id = thread_id or str(uuid.uuid4())
            
            # Send transcription to agent
            response = send_message_to_agent(
                message=transcription,
                user_id=user_id,
                thread_id=thread_id
            )
            
            # Generate TTS audio if requested and TTS is available
            audio_url = None
            print(f"[TTS] enable_tts={enable_tts}, tts_engine={tts is not None}")
            if enable_tts and tts is not None:
                try:
                    print(f"[TTS] Generating audio for response: {response[:50]}...")
                    # Create audio responses directory
                    audio_dir = Path(__file__).parent / "audio_responses"
                    audio_dir.mkdir(exist_ok=True)
                    
                    # Generate audio with unique filename
                    audio_id = str(uuid.uuid4())
                    audio_filename = f"response_{audio_id}.wav"
                    audio_path = audio_dir / audio_filename
                    
                    # Generate TTS audio
                    import soundfile as sf
                    samples, sample_rate = tts.kokoro.create(response, voice=tts.voice, speed=tts.speed)
                    sf.write(str(audio_path), samples, sample_rate)
                    
                    # Return URL to audio file
                    audio_url = f"/audio/{audio_filename}"
                    print(f"[TTS] Audio generated successfully: {audio_url}")
                    
                except Exception as e:
                    print(f"[TTS] Warning: Could not generate TTS audio: {e}")
                    import traceback
                    traceback.print_exc()
                    # Continue without TTS if it fails
            else:
                print("[TTS] Skipping TTS generation")
            
            result = VoiceTranscriptionResponse(
                transcription=transcription,
                response=response,
                user_id=user_id,
                thread_id=thread_id,
                audio_url=audio_url
            )
            print(f"[API] Returning response with audio_url: {audio_url}")
            return result
            
        finally:
            # Clean up temp file
            try:
                os.unlink(temp_path)
            except Exception:
                pass
                
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing voice: {str(e)}")


@app.post("/api/voice/speak")
async def text_to_speech(text: str, voice: str = "af_sarah"):
    """
    Convert text to speech and return audio file.
    
    Args:
        text: Text to convert to speech
        voice: Voice to use (af_sarah, af_bella, af_nicole, am_adam, am_michael)
    """
    try:
        # Load TTS engine
        _, tts = get_voice_engines()
        if tts is None:
            raise HTTPException(status_code=503, detail="Text-to-speech service not available")
        
        # Generate speech
        import soundfile as sf
        import io
        
        samples, sample_rate = tts.kokoro.create(text, voice=voice, speed=1.0)
        
        # Convert to audio bytes
        audio_buffer = io.BytesIO()
        sf.write(audio_buffer, samples, sample_rate, format='WAV')
        audio_buffer.seek(0)
        
        return StreamingResponse(
            audio_buffer,
            media_type="audio/wav",
            headers={"Content-Disposition": "attachment; filename=speech.wav"}
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating speech: {str(e)}")


@app.get("/api/todos", response_model=TodoListResponse)
async def get_todos(user_id: str = "default-user"):
    """
    Get all todos for a user.
    """
    try:
        session = get_or_create_session(user_id)
        
        # Retrieve todos from store
        namespace = ("todo", user_id)
        memories = session["store"].search(namespace)
        
        todos = [mem.value for mem in memories]
        
        return TodoListResponse(
            user_id=user_id,
            todos=todos,
            count=len(todos)
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving todos: {str(e)}")


@app.get("/api/profile")
async def get_profile(user_id: str = "default-user"):
    """
    Get user profile information.
    """
    try:
        session = get_or_create_session(user_id)
        
        # Retrieve profile from store
        namespace = ("profile", user_id)
        memories = session["store"].search(namespace)
        
        if memories:
            profile = memories[0].value
            return {"user_id": user_id, "profile": profile}
        else:
            return {"user_id": user_id, "profile": None}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving profile: {str(e)}")


@app.delete("/api/session/{user_id}")
async def clear_session(user_id: str):
    """
    Clear a user's session and start fresh.
    """
    try:
        if user_id in user_sessions:
            del user_sessions[user_id]
            return {"message": f"Session cleared for user {user_id}"}
        else:
            return {"message": f"No session found for user {user_id}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error clearing session: {str(e)}")


# ============================================================================
# FastRTC Endpoints
# ============================================================================
# NOTE: FastRTC Stream automatically creates its own endpoints when mounted via .mount(app)
# No manual endpoints needed - the Stream handles everything!

# ============================================================================
# Static File Serving (for FastRTC client)
# ============================================================================

@app.get("/client")
async def serve_client():
    """Legacy endpoint - redirects to main web interface"""
    return FileResponse(Path(__file__).parent / "web" / "index.html")


@app.get("/fastrtc")
async def serve_fastrtc_test():
    """Serve the FastRTC test page for real-time voice"""
    fastrtc_path = Path(__file__).parent / "web" / "fastrtc_test.html"
    
    if fastrtc_path.exists():
        return FileResponse(fastrtc_path)
    else:
        raise HTTPException(status_code=404, detail="FastRTC test page not found")


# ============================================================================
# Startup/Shutdown Events
# ============================================================================



if __name__ == "__main__":
    import uvicorn
    
    # Run the server
    uvicorn.run(
        "api:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
