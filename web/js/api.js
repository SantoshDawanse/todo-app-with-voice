// API Client
const API = {
    // Send text message to AI
    async sendMessage(message) {
        const response = await fetch(`${CONFIG.API_BASE_URL}/api/message`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: message,
                user_id: CONFIG.USER_ID,
                thread_id: CONFIG.THREAD_ID
            })
        });
        
        if (!response.ok) {
            throw new Error(`API Error: ${response.statusText}`);
        }
        
        const data = await response.json();
        CONFIG.THREAD_ID = data.thread_id;
        return data;
    },
    
    // Get todos
    async getTodos() {
        const response = await fetch(
            `${CONFIG.API_BASE_URL}/api/todos?user_id=${CONFIG.USER_ID}`
        );
        
        if (!response.ok) {
            throw new Error(`API Error: ${response.statusText}`);
        }
        
        return await response.json();
    },
    
    // Transcribe voice
    async transcribeVoice(audioBlob, enableTts = true) {
        const formData = new FormData();
        formData.append('audio', audioBlob, 'recording.wav');
        formData.append('user_id', CONFIG.USER_ID);
        if (CONFIG.THREAD_ID) {
            formData.append('thread_id', CONFIG.THREAD_ID);
        }
        // Convert boolean to string for form data
        formData.append('enable_tts', enableTts ? 'true' : 'false');
        
        const response = await fetch(`${CONFIG.API_BASE_URL}/api/voice/transcribe`, {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            throw new Error(`API Error: ${response.statusText}`);
        }
        
        const data = await response.json();
        CONFIG.THREAD_ID = data.thread_id;
        
        return data;
    },
    
    // Check health
    async checkHealth() {
        const response = await fetch(`${CONFIG.API_BASE_URL}/health`);
        
        if (!response.ok) {
            throw new Error(`API Error: ${response.statusText}`);
        }
        
        return await response.json();
    }
};
