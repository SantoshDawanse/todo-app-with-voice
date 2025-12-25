"""
FastRTC handler for real-time voice communication with TTS support.
Uses FastRTC's built-in Kokoro TTS and async stream handling.
"""

import logging
import numpy as np
from typing import Optional, Dict, Callable

# Try to import FastRTC components
try:
    from fastrtc import (
        Stream,
        ReplyOnPause,
        get_tts_model,
        get_stt_model,
        KokoroTTSOptions
    )
    FASTRTC_AVAILABLE = True
except ImportError as e:
    FASTRTC_AVAILABLE = False
    # Define dummy classes for graceful degradation
    class Stream:
        pass
    class ReplyOnPause:
        pass
    def get_tts_model(*args, **kwargs):
        return None
    def get_stt_model(*args, **kwargs):
        return None
    class KokoroTTSOptions:
        pass
    print(f"Warning: fastrtc not available: {e}. Install with: pip install fastrtc[stt,tts]")

logger = logging.getLogger(__name__)


def create_voice_assistant_generator(stt_model, tts_model, on_transcription_callback, tts_options=None):
    """
    Create an async generator for voice assistant that processes audio through STT -> AI -> TTS.
    This is the correct pattern according to FastRTC documentation.
    
    Args:
        stt_model: FastRTC STT model instance
        tts_model: FastRTC TTS model instance
        on_transcription_callback: Async callback function to process transcribed text
        tts_options: Optional KokoroTTSOptions for TTS customization
    
    Returns:
        Async generator function compatible with ReplyOnPause
    """
    async def response_generator(audio: tuple[int, np.ndarray]):
        """
        Process incoming audio and yield audio response chunks.
        
        Args:
            audio: Tuple of (sample_rate, audio_array) - entire audio until user stopped
            
        Yields:
            Audio chunks as (sample_rate, numpy_array) tuples
        """
        try:
            sample_rate, audio_array = audio
            
            logger.info(f"🔊 Processing audio - Shape: {audio_array.shape}, Sample Rate: {sample_rate}Hz")
            
            # Validate audio input
            if audio_array is None or len(audio_array) == 0:
                logger.warning("⚠️ Empty audio received, skipping")
                return
            
            if not stt_model:
                logger.warning("⚠️ No STT model available")
                return
            
            # Perform speech-to-text
            logger.info("📝 Transcribing audio...")
            text = stt_model.stt(audio)
            
            if not text or not text.strip():
                logger.warning("⚠️ STT returned empty text")
                return
            
            logger.info(f"🎤 User said: '{text}'")
            
            # Process text with AI assistant
            try:
                response_text = await on_transcription_callback(text)
                logger.info(f"🤖 Assistant response: '{response_text[:100]}{'...' if len(response_text) > 100 else ''}'")
            except Exception as e:
                logger.error(f"❌ Error getting AI response: {e}", exc_info=True)
                return
            
            # Generate TTS audio response
            if not tts_model or not response_text:
                logger.warning(f"⚠️ No TTS model or empty response (TTS: {tts_model is not None})")
                return
            
            logger.info("🔊 Generating TTS audio...")
            
            # Stream TTS audio chunks asynchronously
            chunk_count = 0
            async for audio_chunk in tts_model.stream_tts(response_text, options=tts_options):
                chunk_count += 1
                logger.debug(f"✅ Yielding audio chunk #{chunk_count}")
                yield audio_chunk
            
            logger.info(f"✅ Finished streaming {chunk_count} audio chunks")
            
        except Exception as e:
            logger.error(f"❌ Error in response generator: {e}", exc_info=True)
    
    return response_generator


class FastRTCManager:
    """
    Manages FastRTC Stream instances with voice assistant capabilities.
    Uses the proper FastRTC pattern: Stream(handler=ReplyOnPause(generator))
    """
    
    def __init__(self):
        self.streams: Dict[str, 'Stream'] = {}
        logger.info("FastRTCManager initialized")
    
    def create_stream(
        self,
        on_transcription: Optional[Callable] = None,
        startup_message: Optional[str] = None,
        voice: str = "af_sarah",
        speed: float = 1.0,
        lang: str = "en-us",
        can_interrupt: bool = True,
        stt_model_name: str = "moonshine/base"
    ):
        """
        Create a new FastRTC Stream with voice assistant.
        
        Args:
            on_transcription: Async callback for handling transcriptions
            startup_message: Optional welcome message to play when connection starts
            voice: TTS voice to use (af_sarah, af_bella, af_nicole, am_adam, am_michael)
            speed: TTS speech speed (default: 1.0)
            lang: TTS language (default: en-us)
            can_interrupt: Whether user can interrupt the response (default: True)
            stt_model_name: STT model to use (moonshine/base or moonshine/tiny)
            
        Returns:
            FastRTC Stream instance
        """
        if not FASTRTC_AVAILABLE:
            raise ImportError(
                "fastrtc is required but not installed. "
                "Install with: pip install fastrtc[stt,tts]"
            )
        
        logger.info("🔧 Creating FastRTC Stream with voice assistant")
        
        # Initialize models
        try:
            logger.info(f"🔄 Loading models (STT: {stt_model_name}, TTS: kokoro)")
            stt_model = get_stt_model(model=stt_model_name)
            tts_model = get_tts_model(model="kokoro")
            tts_options = KokoroTTSOptions(voice=voice, speed=speed, lang=lang)
            logger.info(f"✅ Models loaded (voice={voice}, speed={speed})")
        except Exception as e:
            logger.error(f"❌ Failed to load models: {e}", exc_info=True)
            raise
        
        # Create response generator
        response_generator = create_voice_assistant_generator(
            stt_model=stt_model,
            tts_model=tts_model,
            on_transcription_callback=on_transcription,
            tts_options=tts_options
        )
        
        # Create startup function if message provided
        startup_fn = None
        if startup_message:
            async def startup():
                """Startup function that plays welcome message (async generator)"""
                logger.info(f"🔊 Playing startup message: {startup_message}")
                print(f"🔊 [STARTUP] Generating TTS for: {startup_message}")
                chunk_count = 0
                async for chunk in tts_model.stream_tts(startup_message, options=tts_options):
                    chunk_count += 1
                    print(f"🔊 [STARTUP] Yielding chunk #{chunk_count}")
                    yield chunk
                print(f"🔊 [STARTUP] Finished - yielded {chunk_count} chunks")
            startup_fn = startup
            logger.info(f"✅ Startup function created for message: '{startup_message}'")
        else:
            logger.info("ℹ️  No startup message configured")
        
        # Create ReplyOnPause handler
        handler = ReplyOnPause(
            response_generator,
            startup_fn=startup_fn,
            can_interrupt=can_interrupt
        )
        
        # Create Stream
        stream = Stream(
            handler=handler,
            modality="audio",
            mode="send-receive"
        )
        
        logger.info("✅ FastRTC Stream created successfully")
        return stream


# Global manager and stream instance
fastrtc_manager = FastRTCManager()
fastrtc_stream = None
