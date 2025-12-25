// Voice Handler
const Voice = {
    mediaRecorder: null,
    audioChunks: [],
    isRecording: false,
    stream: null,
    
    async startRecording() {
        try {
            this.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            this.mediaRecorder = new MediaRecorder(this.stream);
            this.audioChunks = [];
            
            this.mediaRecorder.ondataavailable = (event) => {
                this.audioChunks.push(event.data);
            };
            
            this.mediaRecorder.onstop = async () => {
                const audioBlob = new Blob(this.audioChunks, { type: 'audio/wav' });
                await this.handleAudioBlob(audioBlob);
            };
            
            this.mediaRecorder.start();
            this.isRecording = true;
            
            return true;
        } catch (error) {
            console.error('Error starting recording:', error);
            UI.showError('Microphone access denied. Please enable microphone permissions.');
            return false;
        }
    },
    
    stopRecording() {
        if (this.mediaRecorder && this.isRecording) {
            this.mediaRecorder.stop();
            this.isRecording = false;
            
            // Stop all tracks
            if (this.stream) {
                this.stream.getTracks().forEach(track => track.stop());
            }
        }
    },
    
    async handleAudioBlob(audioBlob) {
        UI.showStatus('Processing voice...', 'warning');
        
        try {
            const result = await API.transcribeVoice(audioBlob);
            
            UI.addMessage('user', `🎤 ${result.transcription}`);
            UI.addMessage('assistant', result.response);
            
            // Play audio response if available
            if (result.audio_url) {
                await this.playAudioResponse(result.audio_url);
            } else {
                UI.showStatus('Ready', 'success');
            }
            
            if (CONFIG.AUTO_LOAD_TODOS) {
                await UI.loadTodos();
            }
            
        } catch (error) {
            console.error('Error transcribing voice:', error);
            UI.showError('Failed to process voice. Make sure the server is running.');
        }
    },
    
    async playAudioResponse(audioUrl) {
        try {
            const fullUrl = `${CONFIG.API_BASE_URL}${audioUrl}`;
            const audio = new Audio(fullUrl);
            
            // Show speaking indicator
            UI.showStatus('🔊 Speaking...', 'info');
            
            // Wait for audio to finish
            return new Promise((resolve, reject) => {
                audio.onended = () => {
                    UI.showStatus('Ready', 'success');
                    resolve();
                };
                
                audio.onerror = (e) => {
                    console.error('Audio playback error:', audio.error);
                    UI.showStatus('Ready', 'success');
                    reject(new Error(`Audio error: ${audio.error?.message || 'Unknown error'}`));
                };
                
                // Start playing
                audio.play().catch(err => {
                    console.error('Error playing audio:', err);
                    UI.showStatus('Ready', 'success');
                    reject(err);
                });
            });
        } catch (error) {
            console.error('Error in playAudioResponse:', error);
            UI.showStatus('Ready', 'success');
        }
    }
};
