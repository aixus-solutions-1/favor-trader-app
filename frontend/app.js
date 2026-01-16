/**
 * Favor Trader - Frontend Application
 * ====================================
 * 
 * Single-page application that communicates with the FastAPI backend.
 * 
 * TEACHING POINTS:
 * 1. Vanilla JS (no framework) for simplicity and learning
 * 2. All API calls use fetch() - modern, promise-based HTTP
 * 3. State is minimal - most data fetched fresh from server
 * 4. UI updates are straightforward DOM manipulation
 * 
 * ARCHITECTURE:
 * - State object holds current user and filter
 * - API module wraps all server communication
 * - UI module handles rendering and events
 * - App module coordinates everything
 */

// ---------------------------------------------------------------------------
// CONFIGURATION
// ---------------------------------------------------------------------------

/**
 * API base URL - change this for production deployment.
 * 
 * TEACHING POINT: Using relative URLs ("/api") in production
 * means the frontend and backend share a domain. For local dev,
 * we specify the full URL since they might be on different ports.
 */
const API_BASE = window.location.hostname === 'localhost' 
    ? 'http://localhost:8000' 
    : '';

// ---------------------------------------------------------------------------
// APPLICATION STATE
// ---------------------------------------------------------------------------

/**
 * Minimal state object. Most data is fetched from server as needed.
 * 
 * currentUserId: Which user we're acting as (demo mode)
 * currentFilter: "all", "offer", or "request" for feed filtering
 */
const state = {
    currentUserId: null,
    currentFilter: 'all'
};

// ---------------------------------------------------------------------------
// API MODULE
// ---------------------------------------------------------------------------

/**
 * Wrapper functions for all backend API calls.
 * 
 * TEACHING POINT: Centralizing API calls makes it easy to:
 * - Add authentication headers later
 * - Handle errors consistently
 * - Mock for testing
 * - Change the API structure without updating multiple places
 */
const api = {
    /**
     * Generic fetch wrapper with error handling.
     * All other methods use this internally.
     */
    async request(endpoint, options = {}) {
        const url = `${API_BASE}${endpoint}`;
        const config = {
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            ...options
        };
        
        try {
            const response = await fetch(url, config);
            
            if (!response.ok) {
                const error = await response.json().catch(() => ({}));
                throw new Error(error.detail || `HTTP ${response.status}`);
            }
            
            return await response.json();
        } catch (error) {
            console.error(`API Error [${endpoint}]:`, error);
            throw error;
        }
    },
    
    // User endpoints
    getUsers() {
        return this.request('/users');
    },
    
    createUser(name, bio = '') {
        return this.request('/users', {
            method: 'POST',
            body: JSON.stringify({ name, bio })
        });
    },
    
    // Favor endpoints
    getFavors(filter = null) {
        const params = filter && filter !== 'all' 
            ? `?favor_type=${filter}` 
            : '';
        return this.request(`/favors${params}`);
    },
    
    createFavor(userId, favorType, title, description, category) {
        return this.request('/favors', {
            method: 'POST',
            body: JSON.stringify({
                user_id: userId,
                favor_type: favorType,
                title,
                description,
                category
            })
        });
    },
    
    // Match endpoints
    getMatches(userId = null) {
        const params = userId ? `?user_id=${userId}` : '';
        return this.request(`/matches${params}`);
    },
    
    acceptMatch(matchId, userId) {
        return this.request(`/matches/${matchId}/accept?user_id=${userId}`, {
            method: 'POST'
        });
    },

    getIntroduction(matchId) {
        return this.request(`/matches/${matchId}/introduction`);
    }
};

// ---------------------------------------------------------------------------
// UI MODULE
// ---------------------------------------------------------------------------

/**
 * DOM manipulation and rendering functions.
 * 
 * TEACHING POINT: Separating UI code from logic makes it easier to:
 * - Test business logic without a browser
 * - Swap UI frameworks later if needed
 * - Keep functions small and focused
 */
const ui = {
    // Cache DOM element references for performance
    elements: {
        userSelect: document.getElementById('current-user'),
        favorsList: document.getElementById('favors-list'),
        matchesList: document.getElementById('matches-list'),
        favorForm: document.getElementById('favor-form'),
        filterTabs: document.querySelectorAll('.filter-tabs .tab'),
        navButtons: document.querySelectorAll('.nav-btn'),
        views: document.querySelectorAll('.view'),
        toast: document.getElementById('toast')
    },
    
    /**
     * Show a toast notification.
     * type: 'success', 'error', or default (neutral)
     */
    showToast(message, type = '') {
        const toast = this.elements.toast;
        toast.textContent = message;
        toast.className = `toast ${type} show`;
        
        // Auto-hide after 3 seconds
        setTimeout(() => {
            toast.classList.remove('show');
        }, 3000);
    },
    
    /**
     * Switch between views (feed, post, matches).
     */
    showView(viewName) {
        // Update view visibility
        this.elements.views.forEach(view => {
            view.classList.toggle('active', view.id === `view-${viewName}`);
        });
        
        // Update nav button states
        this.elements.navButtons.forEach(btn => {
            btn.classList.toggle('active', btn.dataset.view === viewName);
        });
    },
    
    /**
     * Populate the user selector dropdown.
     */
    renderUserSelect(users) {
        const select = this.elements.userSelect;
        select.innerHTML = '<option value="">Select a user...</option>';
        
        users.forEach(user => {
            const option = document.createElement('option');
            option.value = user.id;
            option.textContent = user.name;
            select.appendChild(option);
        });
        
        // Restore selection if we had one
        if (state.currentUserId) {
            select.value = state.currentUserId;
        }
    },
    
    /**
     * Render the favors list (feed view).
     * 
     * TEACHING POINT: Building HTML with template literals is clean
     * and readable. For larger apps, consider a template library.
     */
    renderFavors(favors) {
        const list = this.elements.favorsList;
        
        if (favors.length === 0) {
            list.innerHTML = `
                <div class="empty-state">
                    <span class="icon">📭</span>
                    <p>No favors yet. Be the first to post!</p>
                </div>
            `;
            return;
        }
        
        list.innerHTML = favors.map(favor => `
            <article class="favor-card ${favor.favor_type}">
                <span class="type-badge ${favor.favor_type}">
                    ${favor.favor_type === 'offer' ? '🤲 Offering' : '🙋 Requesting'}
                </span>
                <h3 class="title">${escapeHtml(favor.title)}</h3>
                <p class="description">${escapeHtml(favor.description)}</p>
                <div class="meta">
                    <span class="category">${escapeHtml(favor.category)}</span>
                    <span class="user">by ${escapeHtml(favor.user_name || 'Anonymous')}</span>
                </div>
            </article>
        `).join('');
    },
    
    /**
     * Render the matches list.
     */
    renderMatches(matches) {
        const list = this.elements.matchesList;

        if (matches.length === 0) {
            list.innerHTML = `
                <div class="empty-state">
                    <span class="icon">🤝</span>
                    <p>No matches yet. Post an offer or request to get matched!</p>
                </div>
            `;
            return;
        }

        list.innerHTML = matches.map(match => {
            const isConfirmed = match.is_confirmed;

            return `
                <article class="match-card ${isConfirmed ? 'confirmed' : ''}" data-match-id="${match.id}">
                    <div class="match-header">
                        <div class="match-score">
                            <span>${match.confidence_score}% match</span>
                            <div class="bar">
                                <div class="fill" style="width: ${match.confidence_score}%"></div>
                            </div>
                        </div>
                    </div>

                    <div class="match-parties">
                        <div class="match-party">
                            <div class="label">Offering</div>
                            <div class="title">${escapeHtml(match.offer_title)}</div>
                            <div class="user">${escapeHtml(match.offer_user)}</div>
                        </div>
                        <div class="match-arrow">⟷</div>
                        <div class="match-party">
                            <div class="label">Requesting</div>
                            <div class="title">${escapeHtml(match.request_title)}</div>
                            <div class="user">${escapeHtml(match.request_user)}</div>
                        </div>
                    </div>

                    <div class="match-reasoning">
                        ${escapeHtml(match.ai_reasoning)}
                    </div>

                    ${isConfirmed
                        ? `
                            <div class="status-confirmed">✓ Match Confirmed!</div>
                            <div class="match-introduction" id="intro-${match.id}">
                                <button class="btn-get-intro" data-match-id="${match.id}">
                                    Get Introduction Message
                                </button>
                            </div>
                        `
                        : `
                            <div class="match-actions">
                                <button class="btn-accept" data-match-id="${match.id}">
                                    Accept Match
                                </button>
                            </div>
                        `
                    }
                </article>
            `;
        }).join('');

        // Attach event listeners to accept buttons
        list.querySelectorAll('.btn-accept').forEach(btn => {
            btn.addEventListener('click', () => app.acceptMatch(btn.dataset.matchId));
        });

        // Attach event listeners to introduction buttons
        list.querySelectorAll('.btn-get-intro').forEach(btn => {
            btn.addEventListener('click', () => app.getIntroductionMessage(btn.dataset.matchId));
        });
    }
};

// ---------------------------------------------------------------------------
// UTILITY FUNCTIONS
// ---------------------------------------------------------------------------

/**
 * Escape HTML to prevent XSS attacks.
 * 
 * TEACHING POINT: ALWAYS escape user-generated content before
 * inserting into HTML. This prevents script injection attacks.
 */
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ---------------------------------------------------------------------------
// APP MODULE
// ---------------------------------------------------------------------------

/**
 * Main application logic and event handlers.
 */
const app = {
    /**
     * Initialize the application.
     * Called once when the page loads.
     */
    async init() {
        console.log('🚀 Favor Trader initializing...');
        
        // Set up event listeners
        this.bindEvents();
        
        // Load initial data
        await this.loadUsers();
        await this.loadFavors();
        
        console.log('✓ Favor Trader ready!');
    },
    
    /**
     * Bind all event listeners.
     */
    bindEvents() {
        // User selector
        ui.elements.userSelect.addEventListener('change', (e) => {
            state.currentUserId = e.target.value ? parseInt(e.target.value) : null;
            this.loadMatches(); // Refresh matches for new user
        });
        
        // Navigation buttons
        ui.elements.navButtons.forEach(btn => {
            btn.addEventListener('click', () => {
                const view = btn.dataset.view;
                ui.showView(view);
                
                // Refresh data when switching views
                if (view === 'feed') this.loadFavors();
                if (view === 'matches') this.loadMatches();
            });
        });
        
        // Filter tabs
        ui.elements.filterTabs.forEach(tab => {
            tab.addEventListener('click', () => {
                // Update active state
                ui.elements.filterTabs.forEach(t => t.classList.remove('active'));
                tab.classList.add('active');
                
                // Apply filter
                state.currentFilter = tab.dataset.filter;
                this.loadFavors();
            });
        });
        
        // Toggle buttons (offer/request)
        document.querySelectorAll('.toggle').forEach(toggle => {
            toggle.addEventListener('click', () => {
                document.querySelectorAll('.toggle').forEach(t => t.classList.remove('active'));
                toggle.classList.add('active');
            });
        });
        
        // Favor form submission
        ui.elements.favorForm.addEventListener('submit', (e) => {
            e.preventDefault();
            this.submitFavor();
        });
    },
    
    /**
     * Load users from API and populate selector.
     */
    async loadUsers() {
        try {
            const users = await api.getUsers();
            ui.renderUserSelect(users);
        } catch (error) {
            ui.showToast('Failed to load users', 'error');
        }
    },
    
    /**
     * Load favors from API with current filter.
     */
    async loadFavors() {
        try {
            const favors = await api.getFavors(state.currentFilter);
            ui.renderFavors(favors);
        } catch (error) {
            ui.showToast('Failed to load favors', 'error');
        }
    },
    
    /**
     * Load matches for current user.
     */
    async loadMatches() {
        if (!state.currentUserId) {
            ui.renderMatches([]);
            return;
        }
        
        try {
            const matches = await api.getMatches(state.currentUserId);
            ui.renderMatches(matches);
        } catch (error) {
            ui.showToast('Failed to load matches', 'error');
        }
    },
    
    /**
     * Submit a new favor from the form.
     */
    async submitFavor() {
        if (!state.currentUserId) {
            ui.showToast('Please select a user first', 'error');
            return;
        }
        
        // Get form values
        const activeToggle = document.querySelector('.toggle.active');
        const favorType = activeToggle?.dataset.type || 'offer';
        const title = document.getElementById('favor-title').value.trim();
        const description = document.getElementById('favor-description').value.trim();
        const category = document.getElementById('favor-category').value;
        
        // Validate
        if (!title || !description) {
            ui.showToast('Please fill in all fields', 'error');
            return;
        }
        
        try {
            await api.createFavor(
                state.currentUserId,
                favorType,
                title,
                description,
                category
            );
            
            // Success! Clear form and switch to feed
            ui.elements.favorForm.reset();
            document.querySelectorAll('.toggle').forEach(t => t.classList.remove('active'));
            document.querySelector('.toggle[data-type="offer"]').classList.add('active');
            
            ui.showToast('Posted! Checking for matches...', 'success');
            
            // Switch to feed and refresh
            ui.showView('feed');
            await this.loadFavors();
            await this.loadMatches();
            
        } catch (error) {
            ui.showToast(`Failed to post: ${error.message}`, 'error');
        }
    },
    
    /**
     * Accept a match.
     */
    async acceptMatch(matchId) {
        if (!state.currentUserId) {
            ui.showToast('Please select a user first', 'error');
            return;
        }

        try {
            const result = await api.acceptMatch(matchId, state.currentUserId);

            if (result.is_confirmed) {
                ui.showToast('Match confirmed! 🎉', 'success');
            } else {
                ui.showToast('Accepted! Waiting for other party...', 'success');
            }

            await this.loadMatches();

        } catch (error) {
            ui.showToast(`Failed to accept: ${error.message}`, 'error');
        }
    },

    /**
     * Get and display the introduction message for a confirmed match.
     */
    async getIntroductionMessage(matchId) {
        const introContainer = document.getElementById(`intro-${matchId}`);
        if (!introContainer) return;

        // Show loading state
        introContainer.innerHTML = '<p class="loading">Generating introduction...</p>';

        try {
            const result = await api.getIntroduction(matchId);

            // Display the introduction message
            introContainer.innerHTML = `
                <div class="introduction-message">
                    <h4>Introduction</h4>
                    <p>${escapeHtml(result.introduction)}</p>
                </div>
            `;

        } catch (error) {
            ui.showToast(`Failed to get introduction: ${error.message}`, 'error');
            introContainer.innerHTML = `
                <button class="btn-get-intro" data-match-id="${matchId}">
                    Get Introduction Message
                </button>
            `;
            // Reattach event listener
            introContainer.querySelector('.btn-get-intro').addEventListener('click', () =>
                this.getIntroductionMessage(matchId)
            );
        }
    }
};

// ---------------------------------------------------------------------------
// BOOTSTRAP
// ---------------------------------------------------------------------------

// Start the app when DOM is ready
document.addEventListener('DOMContentLoaded', () => app.init());

// Register service worker for PWA (offline support)
if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
        navigator.serviceWorker.register('/static/sw.js')
            .then(reg => console.log('SW registered:', reg.scope))
            .catch(err => console.log('SW registration failed:', err));
    });
}
