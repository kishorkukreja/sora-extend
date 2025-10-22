// API base URL
const API_BASE = window.location.origin;

// Check authentication
const token = localStorage.getItem('token');
if (!token) {
    window.location.href = '/login';
}

// Headers for authenticated requests
const authHeaders = {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json',
};

// Current user and videos
let currentUser = null;
let videos = [];
let pollingInterval = null;

// Initialize dashboard
async function init() {
    try {
        // Get current user
        const userResponse = await fetch(`${API_BASE}/api/auth/me`, {
            headers: authHeaders,
        });

        if (!userResponse.ok) {
            if (userResponse.status === 401) {
                localStorage.removeItem('token');
                window.location.href = '/login';
                return;
            }
            throw new Error('Failed to fetch user data');
        }

        currentUser = await userResponse.json();
        document.getElementById('username').textContent = currentUser.username;

        // Load videos
        await loadVideos();

        // Start polling for video updates
        startPolling();

    } catch (error) {
        console.error('Initialization error:', error);
        alert('Failed to load dashboard: ' + error.message);
    }
}

// Load videos
async function loadVideos() {
    try {
        const response = await fetch(`${API_BASE}/api/videos`, {
            headers: authHeaders,
        });

        if (!response.ok) {
            throw new Error('Failed to fetch videos');
        }

        const data = await response.json();
        videos = data.videos;

        // Update credits display
        document.getElementById('credits').textContent = data.remaining_credits;

        // Disable create button if no credits left
        const createBtn = document.getElementById('create-btn');
        if (data.remaining_credits <= 0) {
            createBtn.disabled = true;
            createBtn.textContent = 'No Credits Remaining';
        } else {
            createBtn.disabled = false;
            createBtn.textContent = 'Create Video';
        }

        // Render videos
        renderVideos();

    } catch (error) {
        console.error('Error loading videos:', error);
    }
}

// Render videos
function renderVideos() {
    const container = document.getElementById('videos-container');

    if (videos.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <h3>No videos yet</h3>
                <p>Create your first extended Sora video above!</p>
            </div>
        `;
        return;
    }

    container.innerHTML = videos.map(video => `
        <div class="video-card" data-id="${video.id}">
            <span class="status ${video.status}">${video.status.toUpperCase()}</span>
            <h3>${video.base_prompt.substring(0, 60)}${video.base_prompt.length > 60 ? '...' : ''}</h3>
            <div class="video-info">
                <p><strong>Duration:</strong> ${video.seconds_per_segment * video.num_generations}s (${video.num_generations} segments)</p>
                <p><strong>Created:</strong> ${new Date(video.created_at).toLocaleString()}</p>
            </div>
            ${video.status === 'processing' || video.status === 'queued' ? `
                <div class="progress-bar">
                    <div class="progress-bar-fill" style="width: ${video.progress}%"></div>
                </div>
                <p style="font-size: 12px; color: #666; margin-top: 5px;">Progress: ${video.progress}%</p>
            ` : ''}
            ${video.status === 'failed' ? `
                <p style="color: #dc3545; font-size: 14px; margin-top: 10px;">${video.error_message || 'Generation failed'}</p>
            ` : ''}
            <div class="video-actions">
                ${video.status === 'completed' ? `
                    <button class="btn btn-success btn-small" onclick="viewVideo(${video.id})">View</button>
                    <button class="btn btn-primary btn-small" onclick="downloadVideo(${video.id})">Download</button>
                ` : ''}
                ${video.status !== 'processing' && video.status !== 'queued' ? `
                    <button class="btn btn-danger btn-small" onclick="deleteVideo(${video.id})">Delete</button>
                ` : ''}
            </div>
        </div>
    `).join('');
}

// Start polling for updates
function startPolling() {
    // Poll every 5 seconds for updates
    pollingInterval = setInterval(async () => {
        // Only poll if there are active videos
        const hasActiveVideos = videos.some(v => v.status === 'processing' || v.status === 'queued');
        if (hasActiveVideos) {
            await loadVideos();
        }
    }, 5000);
}

// Stop polling
function stopPolling() {
    if (pollingInterval) {
        clearInterval(pollingInterval);
        pollingInterval = null;
    }
}

// Create video form submission
document.getElementById('createVideoForm').addEventListener('submit', async (e) => {
    e.preventDefault();

    const basePrompt = document.getElementById('base-prompt').value;
    const secondsPerSegment = parseInt(document.getElementById('seconds-per-segment').value);
    const numGenerations = parseInt(document.getElementById('num-generations').value);
    const errorDiv = document.getElementById('create-error');
    const createBtn = document.getElementById('create-btn');

    errorDiv.textContent = '';
    errorDiv.classList.remove('show');

    createBtn.disabled = true;
    createBtn.textContent = 'Creating...';

    try {
        const response = await fetch(`${API_BASE}/api/videos`, {
            method: 'POST',
            headers: authHeaders,
            body: JSON.stringify({
                base_prompt: basePrompt,
                seconds_per_segment: secondsPerSegment,
                num_generations: numGenerations,
            }),
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || 'Failed to create video');
        }

        // Clear form
        document.getElementById('createVideoForm').reset();

        // Reload videos
        await loadVideos();

        // Scroll to videos section
        document.getElementById('videos-container').scrollIntoView({ behavior: 'smooth' });

    } catch (error) {
        errorDiv.textContent = error.message;
        errorDiv.classList.add('show');
        createBtn.disabled = false;
        createBtn.textContent = 'Create Video';
    }
});

// Update total duration display
function updateTotalDuration() {
    const secondsPerSegment = parseInt(document.getElementById('seconds-per-segment').value);
    const numGenerations = parseInt(document.getElementById('num-generations').value);
    const totalSeconds = secondsPerSegment * numGenerations;
    document.getElementById('total-duration').textContent = `${totalSeconds} seconds`;
}

document.getElementById('seconds-per-segment').addEventListener('change', updateTotalDuration);
document.getElementById('num-generations').addEventListener('change', updateTotalDuration);

// View video
async function viewVideo(videoId) {
    const video = videos.find(v => v.id === videoId);
    if (!video) return;

    const modal = document.getElementById('video-modal');
    const modalBody = document.getElementById('modal-body');

    modalBody.innerHTML = `
        <p><strong>Prompt:</strong> ${video.base_prompt}</p>
        <p><strong>Duration:</strong> ${video.seconds_per_segment * video.num_generations} seconds</p>
        <p><strong>Status:</strong> ${video.status}</p>
        <video controls>
            <source src="${API_BASE}/api/videos/${videoId}/download" type="video/mp4">
            Your browser does not support the video tag.
        </video>
        <div style="margin-top: 20px;">
            <button class="btn btn-primary" onclick="downloadVideo(${videoId})">Download Video</button>
        </div>
    `;

    modal.style.display = 'block';
}

// Download video
function downloadVideo(videoId) {
    window.open(`${API_BASE}/api/videos/${videoId}/download`, '_blank');
}

// Delete video
async function deleteVideo(videoId) {
    if (!confirm('Are you sure you want to delete this video?')) {
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/api/videos/${videoId}`, {
            method: 'DELETE',
            headers: authHeaders,
        });

        if (!response.ok) {
            throw new Error('Failed to delete video');
        }

        // Reload videos
        await loadVideos();

    } catch (error) {
        alert('Failed to delete video: ' + error.message);
    }
}

// Logout
document.getElementById('logout-btn').addEventListener('click', () => {
    localStorage.removeItem('token');
    window.location.href = '/login';
});

// Close modal
document.querySelector('.close').addEventListener('click', () => {
    document.getElementById('video-modal').style.display = 'none';
});

window.addEventListener('click', (e) => {
    const modal = document.getElementById('video-modal');
    if (e.target === modal) {
        modal.style.display = 'none';
    }
});

// Initialize on page load
init();

// Clean up polling on page unload
window.addEventListener('beforeunload', stopPolling);
