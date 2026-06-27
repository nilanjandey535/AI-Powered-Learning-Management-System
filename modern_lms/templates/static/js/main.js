/* ========================================
   LearnSync AI - Main JavaScript
   Interactive Features & Animations
   ======================================== */

// ========================================
// Chat Panel Functionality
// ========================================

let chatOpen = false;

function toggleChat() {
    const chatPanel = document.getElementById('chat-panel');
    const chatIcon = document.getElementById('chat-toggle-icon');
    
    if (chatPanel) {
        chatOpen = !chatOpen;
        
        if (chatOpen) {
            chatPanel.classList.remove('collapsed');
            chatIcon.textContent = '▲';
        } else {
            chatPanel.classList.add('collapsed');
            chatIcon.textContent = '▼';
        }
    }
}

function sendMessage() {
    const input = document.getElementById('chat-input');
    const messagesContainer = document.getElementById('chat-messages');
    
    if (!input || !messagesContainer) return;
    
    const message = input.value.trim();
    if (!message) return;
    
    // Add user message
    const userMessage = document.createElement('div');
    userMessage.className = 'chat-message user';
    userMessage.textContent = message;
    messagesContainer.appendChild(userMessage);
    
    // Clear input
    input.value = '';
    
    // Scroll to bottom
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
    
    // Simulate AI typing
    setTimeout(() => {
        const typingMessage = document.createElement('div');
        typingMessage.className = 'chat-message ai';
        typingMessage.innerHTML = '<em>Typing...</em>';
        messagesContainer.appendChild(typingMessage);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
        
        // Simulate AI response
        setTimeout(() => {
            typingMessage.remove();
            const aiMessage = document.createElement('div');
            aiMessage.className = 'chat-message ai';
            aiMessage.textContent = generateAIResponse(message);
            messagesContainer.appendChild(aiMessage);
            messagesContainer.scrollTop = messagesContainer.scrollHeight;
        }, 1500);
    }, 500);
}

function handleChatKeyPress(event) {
    if (event.key === 'Enter') {
        sendMessage();
    }
}

function generateAIResponse(message) {
    // Simple AI response simulation
    const lowerMessage = message.toLowerCase();
    
    if (lowerMessage.includes('closure')) {
        return "A closure is a function that has access to variables in its outer (enclosing) scope. Would you like me to explain with an example?";
    } else if (lowerMessage.includes('help')) {
        return "I can help you with:\n• Understanding concepts\n• Practice problems\n• Study tips\n• Quiz preparation\nWhat would you like to work on?";
    } else if (lowerMessage.includes('quiz')) {
        return "Ready to take a quiz? I recommend starting with JavaScript Closures. You can find it on the Quiz page!";
    } else if (lowerMessage.includes('progress')) {
        return "Your progress looks good! You've improved 12% this week. Keep focusing on JavaScript closures and async/await.";
    } else if (lowerMessage.includes('struggle') || lowerMessage.includes('hard')) {
        return "It's normal to find closures challenging! Try the 'Explain like I'm a beginner' button on the learning page for a simplified explanation.";
    } else if (lowerMessage.includes('tip') || lowerMessage.includes('advice')) {
        return "Pro tip: Practice coding closures daily for 30 minutes. Build small projects like counters or memoization functions!";
    } else {
        return "That's a great question! Based on your learning pattern, I'd recommend reviewing the JavaScript Closures module. Would you like specific practice problems?";
    }
}

// ========================================
// Toast Notification System
// ========================================

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;
    
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    let icon = 'ℹ️';
    if (type === 'success') icon = '✅';
    else if (type === 'warning') icon = '⚠️';
    else if (type === 'error') icon = '❌';
    
    toast.innerHTML = `
        <div class="flex-between">
            <p>${icon} ${message}</p>
            <button onclick="this.parentElement.parentElement.remove()" style="background: none; border: none; cursor: pointer; font-size: 1.2rem;">×</button>
        </div>
    `;
    
    container.appendChild(toast);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        if (toast.parentElement) {
            toast.remove();
        }
    }, 5000);
}

// ========================================
// Progress Bar Animations
// ========================================

function animateProgressBars() {
    var progressBars = document.querySelectorAll('.progress-bar-fill');
    
    progressBars.forEach(function(bar) {
        // Get target width from data-width attribute
        var targetWidth = bar.getAttribute('data-width');
        if (targetWidth) {
            // Start from 0 and animate to target width
            bar.style.width = '0%';
            setTimeout(function() {
                bar.style.transition = 'width 1s ease-out';
                bar.style.width = targetWidth;
            }, 300);
        }
    });
}

// ========================================
// Dynamic Greeting Based on Time
// ========================================

function updateGreeting() {
    const greetingElement = document.getElementById('greeting');
    if (!greetingElement) return;
    
    const hour = new Date().getHours();
    let greeting = 'Good Evening';
    let emoji = '🌙';
    
    if (hour < 12) {
        greeting = 'Good Morning';
        emoji = '☀️';
    } else if (hour < 17) {
        greeting = 'Good Afternoon';
        emoji = '🌤️';
    }
    
    greetingElement.textContent = `${greeting}, Nilanjan ${emoji}`;
}

// ========================================
// Scroll Animations
// ========================================

function setupScrollAnimations() {
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.style.opacity = '1';
                entry.target.style.transform = 'translateY(0)';
            }
        });
    }, {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    });
    
    document.querySelectorAll('.animate-slideUp').forEach(element => {
        element.style.opacity = '0';
        element.style.transform = 'translateY(20px)';
        element.style.transition = 'all 0.6s ease';
        observer.observe(element);
    });
}

// ========================================
// Local Storage for User Progress
// ========================================

function saveProgress(key, data) {
    try {
        localStorage.setItem(`learnsync_${key}`, JSON.stringify(data));
    } catch (error) {
        console.error('Error saving progress:', error);
    }
}

function getProgress(key) {
    try {
        const data = localStorage.getItem(`learnsync_${key}`);
        return data ? JSON.parse(data) : null;
    } catch (error) {
        console.error('Error retrieving progress:', error);
        return null;
    }
}

// ========================================
// Keyboard Shortcuts
// ========================================

function setupKeyboardShortcuts() {
    document.addEventListener('keydown', (e) => {
        // Ctrl + K or Cmd + K to toggle chat
        if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
            e.preventDefault();
            toggleChat();
        }
        
        // Escape to close chat
        if (e.key === 'Escape' && chatOpen) {
            toggleChat();
        }
    });
}

// ========================================
// Performance Tracking
// ========================================

function trackUserAction(action) {
    const actions = getProgress('actions') || [];
    actions.push({
        action: action,
        timestamp: new Date().toISOString()
    });
    saveProgress('actions', actions);
}

// ========================================
// Initialize Everything on Page Load
// ========================================

document.addEventListener('DOMContentLoaded', () => {
    // Update greeting
    updateGreeting();
    
    // Animate progress bars
    animateProgressBars();
    
    // Setup scroll animations
    setupScrollAnimations();
    
    // Setup keyboard shortcuts
    setupKeyboardShortcuts();
    
    // Track page view
    trackUserAction(`Viewed: ${window.location.pathname}`);
    
    console.log('LearnSync AI initialized successfully! 🧠');
});

// ========================================
// Utility Functions
// ========================================

// Debounce function for performance
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Format time
function formatTime(seconds) {
    const minutes = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

// Calculate percentage
function calculatePercentage(part, whole) {
    return ((part / whole) * 100).toFixed(2);
}

// Generate random ID
function generateId() {
    return Math.random().toString(36).substr(2, 9);
}

// ========================================
// AI Recommendation Engine (Simulated)
// ========================================

function generateRecommendations() {
    const recommendations = [
        {
            type: 'practice',
            title: 'Practice JavaScript Closures',
            description: 'Complete 10 practice problems',
            priority: 'high'
        },
        {
            type: 'video',
            title: 'Watch Simplified Explanation',
            description: '10-minute video tutorial',
            priority: 'medium'
        },
        {
            type: 'reading',
            title: 'Read Documentation',
            description: 'MDN Web Docs on Closures',
            priority: 'low'
        }
    ];
    
    return recommendations;
}

// ========================================
// Export for use in other scripts
// ========================================

if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        showToast,
        toggleChat,
        sendMessage,
        saveProgress,
        getProgress,
        trackUserAction,
        generateRecommendations
    };
}
