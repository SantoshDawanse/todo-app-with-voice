// UI Controller
const UI = {
    elements: {},
    
    init() {
        // Get DOM elements
        this.elements = {
            messageInput: document.getElementById('messageInput'),
            sendBtn: document.getElementById('sendBtn'),
            voiceBtn: document.getElementById('voiceBtn'),
            voiceIcon: document.getElementById('voiceIcon'),
            messages: document.getElementById('messages'),
            todos: document.getElementById('todos'),
            refreshBtn: document.getElementById('refreshBtn'),
            status: document.getElementById('status'),
            statusText: document.getElementById('statusText')
        };
        
        // Setup event listeners
        this.setupEventListeners();
        
        // Check API health
        this.checkHealth();
        
        // Load initial todos
        this.loadTodos();
    },
    
    setupEventListeners() {
        // Send button
        this.elements.sendBtn.addEventListener('click', () => this.handleSendMessage());
        
        // Enter key in input
        this.elements.messageInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.handleSendMessage();
            }
        });
        
        // Voice button (hold to record)
        this.elements.voiceBtn.addEventListener('mousedown', () => this.handleVoiceStart());
        this.elements.voiceBtn.addEventListener('mouseup', () => this.handleVoiceStop());
        this.elements.voiceBtn.addEventListener('mouseleave', () => {
            if (Voice.isRecording) this.handleVoiceStop();
        });
        
        // Touch events for mobile
        this.elements.voiceBtn.addEventListener('touchstart', (e) => {
            e.preventDefault();
            this.handleVoiceStart();
        });
        this.elements.voiceBtn.addEventListener('touchend', (e) => {
            e.preventDefault();
            this.handleVoiceStop();
        });
        
        // Refresh todos
        this.elements.refreshBtn.addEventListener('click', () => this.loadTodos());
    },
    
    async handleSendMessage() {
        const message = this.elements.messageInput.value.trim();
        if (!message) return;
        
        // Clear input
        this.elements.messageInput.value = '';
        
        // Show user message
        this.addMessage('user', message);
        
        // Disable input while processing
        this.elements.sendBtn.disabled = true;
        this.showStatus('Thinking...', 'warning');
        
        try {
            const result = await API.sendMessage(message);
            this.addMessage('assistant', result.response);
            
            // Reload todos
            if (CONFIG.AUTO_LOAD_TODOS) {
                await this.loadTodos();
            }
            
            this.showStatus('Ready', 'success');
        } catch (error) {
            console.error('Error sending message:', error);
            this.showError('Failed to send message. Make sure the server is running.');
        } finally {
            this.elements.sendBtn.disabled = false;
        }
    },
    
    async handleVoiceStart() {
        const started = await Voice.startRecording();
        if (started) {
            this.elements.voiceBtn.classList.add('recording');
            this.elements.voiceIcon.textContent = '🔴';
            this.addMessage('system', 'Listening... (release to stop)');
        }
    },
    
    handleVoiceStop() {
        if (Voice.isRecording) {
            Voice.stopRecording();
            this.elements.voiceBtn.classList.remove('recording');
            this.elements.voiceIcon.textContent = '🎤';
        }
    },
    
    addMessage(type, content) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${type}`;
        messageDiv.textContent = content;
        
        const timeDiv = document.createElement('div');
        timeDiv.className = 'message-time';
        timeDiv.textContent = new Date().toLocaleTimeString();
        messageDiv.appendChild(timeDiv);
        
        this.elements.messages.appendChild(messageDiv);
        this.elements.messages.scrollTop = this.elements.messages.scrollHeight;
    },
    
    async loadTodos() {
        try {
            const data = await API.getTodos();
            this.renderTodos(data.todos);
        } catch (error) {
            console.error('Error loading todos:', error);
            // Don't show error for initial load
        }
    },
    
    renderTodos(todos) {
        if (!todos || todos.length === 0) {
            this.elements.todos.innerHTML = '<div class="empty-state">No todos yet. Ask me to add some!</div>';
            return;
        }
        
        this.elements.todos.innerHTML = todos.map(todo => {
            const statusClass = todo.status.replace(' ', '-');
            const statusEmoji = this.getStatusEmoji(todo.status);
            
            return `
                <div class="todo-item ${statusClass}">
                    <div class="todo-task">${this.escapeHtml(todo.task)}</div>
                    <div class="todo-meta">
                        <span class="todo-status">${statusEmoji} ${todo.status}</span>
                        ${todo.deadline ? `<span>⏰ ${new Date(todo.deadline).toLocaleDateString()}</span>` : ''}
                        ${todo.time_to_complete ? `<span>⏱️ ${todo.time_to_complete} min</span>` : ''}
                    </div>
                </div>
            `;
        }).join('');
    },
    
    getStatusEmoji(status) {
        const emojis = {
            'not started': '⭕',
            'in progress': '🔄',
            'done': '✅',
            'archived': '📦'
        };
        return emojis[status] || '•';
    },
    
    showStatus(text, type = 'success') {
        this.elements.status.className = `status ${type}`;
        this.elements.statusText.textContent = text;
    },
    
    showError(message) {
        this.addMessage('system', `❌ ${message}`);
        this.showStatus('Error', 'error');
    },
    
    async checkHealth() {
        try {
            const health = await API.checkHealth();
            
            if (!health.voice_enabled) {
                this.elements.voiceBtn.disabled = true;
                this.elements.voiceBtn.title = 'Voice not available';
            }
        } catch (error) {
            console.error('API health check failed:', error);
            this.showError('Cannot connect to server. Make sure it\'s running on port 8000.');
        }
    },
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
};

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    UI.init();
});
