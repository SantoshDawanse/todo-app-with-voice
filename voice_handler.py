"""
Voice handling module for speech-to-text, text-to-speech, and audio recording.
Uses local models for offline operation.
"""

import os
import threading
from pathlib import Path
from typing import Optional
from datetime import datetime

import numpy as np
import sounddevice as sd
from scipy.io import wavfile
import torch

try:
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline
    WHISPER_AVAILABLE = True
except ImportError as e:
    WHISPER_AVAILABLE = False
    print(f"Warning: Whisper dependencies not available: {e}")

try:
    from kokoro_onnx import Kokoro
    KOKORO_AVAILABLE = True
except ImportError:
    KOKORO_AVAILABLE = False
    print("Warning: kokoro-onnx not available, falling back to basic TTS")


class AudioRecorder:
    """Records audio from the microphone while a key is pressed."""
    
    def __init__(self, sample_rate: int = 16000, recordings_dir: str = "recordings", gain: float = 2.0):
        """
        Initialize the audio recorder.
        
        Args:
            sample_rate: Audio sampling rate in Hz (16kHz is optimal for Whisper)
            recordings_dir: Directory to save recordings (relative to project root)
            gain: Audio amplification factor (default 2.0 to boost quiet mics)
        """
        self.sample_rate = sample_rate
        self.gain = gain
        self.recording = []
        self.is_recording = False
        self._stream = None
        
        # Create recordings directory if it doesn't exist
        self.recordings_dir = Path(recordings_dir)
        self.recordings_dir.mkdir(exist_ok=True)
        
    def _audio_callback(self, indata, frames, time, status):
        """Callback function to capture audio data."""
        if status:
            print(f"Audio status: {status}")
        if self.is_recording:
            self.recording.append(indata.copy())
    
    def start_recording(self):
        """Start recording audio from the microphone."""
        self.recording = []
        self.is_recording = True
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            callback=self._audio_callback,
            dtype=np.int16
        )
        self._stream.start()
        
    def stop_recording(self) -> Optional[str]:
        """
        Stop recording and save audio to a WAV file in the recordings directory.
        
        Returns:
            Path to the saved WAV file, or None if recording is empty
        """
        self.is_recording = False
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        
        if not self.recording:
            return None
        
        # Concatenate all recorded chunks
        audio_data = np.concatenate(self.recording, axis=0)
        
        # Calculate audio statistics for debugging
        audio_max = np.abs(audio_data).max()
        audio_rms = np.sqrt(np.mean(audio_data.astype(np.float32)**2))
        duration = len(audio_data) / self.sample_rate
        
        print(f"   🎙️  Audio stats: {duration:.1f}s, max={audio_max}, rms={audio_rms:.0f}")
        
        # CRITICAL: Check if microphone is actually capturing audio
        if audio_max == 0:
            print("   ❌ CRITICAL: Microphone recorded SILENCE!")
            print("   📋 Troubleshooting:")
            print("      1. Open System Preferences > Security & Privacy > Microphone")
            print("      2. Make sure Terminal (or your terminal app) has microphone access")
            print("      3. Try: System Preferences > Sound > Input")
            print("      4. Select your microphone and test with input level meter")
            print("      5. Speak - you should see the meter respond")
        
        # Apply gain to boost audio level (helps with quiet microphones)
        if self.gain != 1.0:
            audio_data = np.clip(audio_data * self.gain, -32768, 32767).astype(np.int16)
            print(f"   🔊 Applied {self.gain}x gain boost")
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"recording_{timestamp}.wav"
        file_path = self.recordings_dir / filename
        
        wavfile.write(str(file_path), self.sample_rate, audio_data)
        return str(file_path)
    
    def test_microphone(self) -> bool:
        """
        Test if a microphone is available.
        
        Returns:
            True if microphone is available, False otherwise
        """
        try:
            devices = sd.query_devices()
            input_devices = [d for d in devices if d['max_input_channels'] > 0]
            return len(input_devices) > 0
        except Exception as e:
            print(f"Error testing microphone: {e}")
            return False


class SpeechToText:
    """Converts speech audio to text using Whisper large-v3."""
    
    def __init__(self, model_name: str = "openai/whisper-large-v3", device: str = None):
        """
        Initialize the speech-to-text model.
        
        Args:
            model_name: HuggingFace model name
            device: Device to run on ("cpu", "cuda", or None for auto)
        """
        if not WHISPER_AVAILABLE:
            raise ImportError("Whisper dependencies required. Install with: pip install transformers torch torchaudio soundfile librosa ffmpeg-python")
        
        print(f"Loading Whisper model ({model_name})...")
        
        # Auto-detect device
        if device is None:
            device = "cuda:0" if torch.cuda.is_available() else "cpu"
        
        self.device = device
        print(f"   Using device: {device}")
        
        # Load model using official recommendations from HF
        try:
            dtype = torch.float16 if torch.cuda.is_available() else torch.float32
            
            # Load model with optimized settings
            model = AutoModelForSpeechSeq2Seq.from_pretrained(
                model_name,
                dtype=dtype,
                low_cpu_mem_usage=True,
                use_safetensors=True
            )
            model.to(device)
            
            processor = AutoProcessor.from_pretrained(model_name)
            
            # Create pipeline with model and processor
            self.pipe = pipeline(
                "automatic-speech-recognition",
                model=model,
                tokenizer=processor.tokenizer,
                feature_extractor=processor.feature_extractor,
                dtype=dtype,
                device=device,
            )
            print("Whisper model loaded successfully!")
        except Exception as e:
            print(f"Error loading model: {e}")
            print("Tip: Make sure transformers>=4.46.0 is installed")
            raise
        
    def transcribe(self, audio_path: str, language: str = "en") -> str:
        """
        Transcribe audio file to text.
        
        Args:
            audio_path: Path to the audio file
            language: Language code (default: "en" for English)
            
        Returns:
            Transcribed text
        """
        try:
            # Transcribe using official recommended settings from HuggingFace
            # Reference: https://huggingface.co/openai/whisper-large-v3
            generate_kwargs = {
                "language": language,
                "task": "transcribe",
                "max_new_tokens": 256,  # Reduced to fit within 448 token limit
                "num_beams": 1,
                "condition_on_prev_tokens": False,
                "compression_ratio_threshold": 1.35,  # zlib compression ratio threshold
                "temperature": (0.0, 0.2, 0.4, 0.6, 0.8, 1.0),  # temperature fallback
                "logprob_threshold": -1.0,
                "no_speech_threshold": 0.6,
            }
            
            result = self.pipe(
                audio_path,
                generate_kwargs=generate_kwargs,
                # Remove chunk_length_s - causes issues with seq2seq models
            )
            
            text = result["text"].strip() if result and "text" in result else ""
            
            if text:
                print(f"   📊 Transcription: {len(text)} characters")
                if len(text) < 10:
                    print("   ⚠️  Short transcription - try speaking louder/longer")
            else:
                print("   ⚠️  No speech detected")
            
            return text
            
        except Exception as e:
            print(f"Error transcribing audio: {e}")
            import traceback
            traceback.print_exc()
            return ""
        finally:
            # Clean up temporary file
            try:
                os.unlink(audio_path)
            except:
                pass


class TextToSpeech:
    """Converts text to speech using Kokoro-82M (high-quality neural TTS)."""
    
    def __init__(self, voice: str = "af_sarah", speed: float = 1.0, 
                 model_file: str = "models/kokoro.onnx", voices_file: str = "models/voices.bin"):
        """
        Initialize the text-to-speech engine.
        
        Args:
            voice: Voice to use (af_sarah, af_bella, af_nicole, am_adam, am_michael, etc.)
            speed: Speech speed multiplier (1.0 is normal)
            model_file: Path to the kokoro.onnx model file
            voices_file: Path to the voices.bin file
        """
        if not KOKORO_AVAILABLE:
            raise ImportError("kokoro-onnx is required. Install with: pip install kokoro-onnx")
        
        print("Loading Kokoro TTS model...")
        
        # Check if model and voices files exist
        model_path = Path(model_file)
        voices_path = Path(voices_file)
        
        if not model_path.exists():
            raise FileNotFoundError(
                f"Model file not found at {model_file}\n"
                "Download it with: curl -L https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx -o kokoro.onnx"
            )
        
        if not voices_path.exists():
            raise FileNotFoundError(
                f"Voices file not found at {voices_file}\n"
                "Download it with: curl -L https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin -o voices.bin"
            )
        
        self.kokoro = Kokoro(str(model_path), str(voices_path))
        self.voice = voice
        self.speed = speed
        self._speaking = False
        self._lock = threading.Lock()
        print("Kokoro TTS model loaded!")
        
    def speak(self, text: str, blocking: bool = True):
        """
        Convert text to speech and play it.
        
        Args:
            text: Text to speak
            blocking: If True, wait for speech to complete before returning
        """
        if not text:
            return
        
        def _speak():
            with self._lock:
                self._speaking = True
            
            try:
                # Generate audio samples with selected voice
                samples, sample_rate = self.kokoro.create(text, voice=self.voice, speed=self.speed)
                
                # Convert to numpy array if needed
                if not isinstance(samples, np.ndarray):
                    samples = np.array(samples)
                
                # Play audio
                sd.play(samples, sample_rate)
                sd.wait()  # Wait for playback to finish
                
            except Exception as e:
                print(f"Error in text-to-speech: {e}")
            finally:
                with self._lock:
                    self._speaking = False
        
        if blocking:
            _speak()
        else:
            # Non-blocking speech in a separate thread
            thread = threading.Thread(target=_speak)
            thread.daemon = True
            thread.start()
    
    def is_speaking(self) -> bool:
        """Check if the engine is currently speaking."""
        with self._lock:
            return self._speaking
    
    def stop(self):
        """Stop current speech."""
        try:
            sd.stop()
        except:
            pass

