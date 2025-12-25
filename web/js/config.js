// Configuration
const CONFIG = {
    API_BASE_URL: 'http://localhost:8000',
    USER_ID: 'default-user',
    THREAD_ID: null,
    AUTO_LOAD_TODOS: true,
    VOICE_ENABLED: true
};

// Save user ID to localStorage for persistence
if (localStorage.getItem('userId')) {
    CONFIG.USER_ID = localStorage.getItem('userId');
} else {
    localStorage.setItem('userId', CONFIG.USER_ID);
}
