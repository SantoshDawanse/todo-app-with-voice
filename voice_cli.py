"""
Voice-enabled CLI for the AI Todo List.
Supports push-to-talk interaction with speech-to-text and text-to-speech.
"""

import sys
import uuid
import time
from typing import Optional

from langchain_core.messages import HumanMessage
from langgraph.store.memory import InMemoryStore

from voice_handler import AudioRecorder, SpeechToText, TextToSpeech


class VoiceTodoCLI:
    """Voice-enabled command-line interface for the todo list."""
    
    def __init__(self, user_id: str = "default-user"):
        """
        Initialize the voice CLI.
        
        Args:
            user_id: User identifier for memory persistence
        """
        self.user_id = user_id
        self.thread_id = str(uuid.uuid4())
        
        # Initialize voice components
        print("Initializing voice interface...")
        self.recorder = AudioRecorder(gain=5.0)  # Boost audio 5x for quiet microphones
        self.stt = SpeechToText()  # Whisper large-v3
        self.tts = TextToSpeech(voice="af_sarah", speed=1.0)  # High-quality Kokoro TTS
        
        # Initialize the LangGraph agent store
        self.store = InMemoryStore()
        
        # Test microphone
        if not self.recorder.test_microphone():
            print("\n⚠️  Warning: No microphone detected!")
            print("Voice input will not be available.\n")
        
        print("\n✅ Voice interface ready!\n")
        
    def process_voice_input(self, duration_seconds: int = 5) -> Optional[str]:
        """
        Record and transcribe voice input.
        
        Args:
            duration_seconds: Recording duration in seconds
            
        Returns:
            Transcribed text or None if recording failed
        """
        print(f"🎤 Recording for {duration_seconds} seconds... SPEAK NOW!")
        
        # Start recording
        self.recorder.start_recording()
        
        # Record for fixed duration with countdown
        for i in range(duration_seconds, 0, -1):
            print(f"   {i}...", end='', flush=True)
            time.sleep(1)
        print(" ✓")
        
        # Stop recording and get file path
        audio_path = self.recorder.stop_recording()
        
        if not audio_path:
            print("❌ No audio recorded")
            return None
        
        print("🔄 Transcribing...")
        
        # Transcribe audio to text
        try:
            text = self.stt.transcribe(audio_path)
            
            if not text or not text.strip():
                print("⚠️  No speech detected in audio")
                print("   Tips:")
                print("   • Speak louder and closer to the microphone")
                print("   • Reduce background noise")
                print("   • Check microphone volume in system settings")
                return None
            
            print(f"📝 You said: \"{text}\"")
            return text
            
        except Exception as e:
            print(f"❌ Transcription error: {e}")
            return None
    
    def send_message(self, message: str) -> str:
        """
        Send a message to the agent and get response.
        
        Args:
            message: User message text
            
        Returns:
            Agent's response text
        """
        # Import and compile graph with store
        from memory_agent import builder
        from langgraph.checkpoint.memory import MemorySaver
        
        # Compile graph with store
        compiled_graph = builder.compile(
            checkpointer=MemorySaver(),
            store=self.store
        )
        
        # Configure the agent with user_id
        config = {
            "configurable": {
                "thread_id": self.thread_id,
                "user_id": self.user_id,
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
    
    def speak_response(self, text: str):
        """
        Speak the response text.
        
        Args:
            text: Text to speak
        """
        print(f"\n🤖 Assistant: {text}\n")
        print("🔊 Speaking...")
        self.tts.speak(text, blocking=True)
        print("✅ Done speaking\n")
    
    def run(self):
        """Run the main CLI loop."""
        print("=" * 60)
        print("  AI Todo List - Voice Interface")
        print("=" * 60)
        print("\nInstructions:")
        print("  • Press ENTER to start 5-second recording")
        print("  • When countdown starts, SPEAK IMMEDIATELY")
        print("  • Speak clearly and close to microphone")
        print("  • Recording stops automatically after 5 seconds")
        print("  • Press Ctrl+C to exit")
        print("\nExamples:")
        print("  • 'Add a todo to buy groceries tomorrow'")
        print("  • 'Show me my current todos'")
        print("  • 'Mark the first task as done'")
        print("  • 'What tasks do I have for today?'")
        print("\n" + "=" * 60)
        print("\nReady! Press ENTER to start...\n")
        
        try:
            while True:
                # Wait for Enter key press to start
                input()
                
                # Process voice input (records for 5 seconds)
                user_input = self.process_voice_input(duration_seconds=5)
                
                if not user_input:
                    print("💭 Press ENTER to try again...\n")
                    continue
                
                # Send to agent and get response
                print("🤔 Processing...")
                try:
                    response = self.send_message(user_input)
                    
                    # Speak the response
                    self.speak_response(response)
                    
                except Exception as e:
                    error_msg = f"Sorry, I encountered an error: {str(e)}"
                    print(f"❌ {error_msg}")
                    self.tts.speak(error_msg, blocking=True)
                
                print("💭 Press ENTER for next message...\n")
                
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            sys.exit(0)


def main():
    """Main entry point for the voice CLI."""
    # Get user ID from command line or use default
    user_id = sys.argv[1] if len(sys.argv) > 1 else "default-user"
    
    # Create and run the CLI
    cli = VoiceTodoCLI(user_id=user_id)
    cli.run()


if __name__ == "__main__":
    main()

