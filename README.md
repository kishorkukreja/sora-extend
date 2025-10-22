# Sora Extend

[![Follow on X](https://img.shields.io/twitter/follow/mattshumer_?style=social)](https://x.com/mattshumer_) [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mshumer/sora-extend/blob/main/Sora_Extend.ipynb)

**Seamlessly generate extended Sora 2 videos beyond OpenAI's 12-second limit.**

OpenAI's Sora video generation model currently restricts output to 12-second clips. By leveraging the final frame of each generation as context for the next, and intelligently breaking down your prompt into coherent segments that mesh well, Sora Extend enables the creation of high-quality, extended-duration videos with continuity.

---

## How it Works

1. **Prompt Deconstruction**

   * Your initial prompt is intelligently broken down into smaller, coherent segments suitable for Sora 2's native generation limits, with additional context that allows each subsequent prompt to have a sense of what happened before it.

2. **Sequential Video Generation**

   * Each prompt segment is independently processed by Sora 2, sequentially, generating video clips that align smoothly both visually and thematically. The final frame of each generated clip is captured and fed into the subsequent generation step as contextual input, helping with visual consistency.

3. **Concatenation**

   * Generated video segments are concatenated automatically, resulting in a single continuous video output without noticeable transitions or interruptions.

---

## Web Application

A full-stack web application is now available! The web app provides:

- **User Authentication**: Secure login and registration system
- **Web Interface**: Easy-to-use interface for creating extended videos
- **Video History**: Track all your video generations
- **Rate Limiting**: 2 video creations per user
- **Progress Tracking**: Real-time updates on video generation status
- **Video Management**: View, download, and delete your videos

### Tech Stack

- **Backend**: FastAPI, SQLAlchemy, JWT authentication
- **Frontend**: HTML, CSS, JavaScript (vanilla)
- **Database**: SQLite (easily switchable to PostgreSQL)
- **Deployment**: Docker, Docker Compose

---

## Quick Start (Jupyter Notebook)

Use the [Jupyter notebook](Sora_Extend.ipynb) for quick experimentation:

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mshumer/sora-extend/blob/main/Sora_Extend.ipynb)

---

## Web App Installation

### Prerequisites

- Docker and Docker Compose installed
- OpenAI API key with Sora 2 access

### Setup

1. **Clone the repository**

```bash
git clone https://github.com/yourusername/sora-extend.git
cd sora-extend
```

2. **Create environment file**

```bash
cp .env.example .env
```

3. **Edit `.env` file with your credentials**

```env
OPENAI_API_KEY=your-openai-api-key-here
SECRET_KEY=generate-a-secure-random-secret-key-here
PLANNER_MODEL=gpt-4o
```

To generate a secure secret key:
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

4. **Build and run with Docker**

```bash
docker-compose up --build
```

5. **Access the application**

Open your browser and navigate to:
```
http://localhost:8000/login
```

### First Time Setup

1. Register a new account at `/login`
2. Login with your credentials
3. You'll be redirected to the dashboard
4. Create your first extended video!

---

## Usage

### Creating a Video

1. **Login** to your account
2. On the **Dashboard**, fill in the video creation form:
   - **Video Prompt**: Describe your video idea (e.g., "Gameplay footage of a game releasing in 2027, a car driving through a futuristic city")
   - **Seconds per Segment**: Choose 4, 8, or 12 seconds
   - **Number of Segments**: Choose 2-6 segments
3. Click **Create Video**
4. Monitor progress in real-time on the dashboard
5. Once complete, **view** or **download** your video

### API Endpoints

The web app provides a REST API:

- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login and get token
- `GET /api/auth/me` - Get current user
- `GET /api/videos` - List all videos for current user
- `POST /api/videos` - Create new video generation job
- `GET /api/videos/{id}` - Get video status
- `GET /api/videos/{id}/download` - Download video file
- `DELETE /api/videos/{id}` - Delete video

---

## Deployment to GCP

### Cloud Run Deployment

1. **Build and push Docker image**

```bash
# Set your GCP project ID
export PROJECT_ID=your-gcp-project-id

# Build image
docker build -t gcr.io/$PROJECT_ID/sora-extend .

# Push to Google Container Registry
docker push gcr.io/$PROJECT_ID/sora-extend
```

2. **Deploy to Cloud Run**

```bash
gcloud run deploy sora-extend \
  --image gcr.io/$PROJECT_ID/sora-extend \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars OPENAI_API_KEY=your-key,SECRET_KEY=your-secret \
  --memory 2Gi \
  --timeout 3600 \
  --max-instances 10
```

3. **Use Cloud SQL for production database** (optional)

Update `DATABASE_URL` to use PostgreSQL:
```bash
--set-env-vars DATABASE_URL=postgresql://user:pass@/dbname?host=/cloudsql/project:region:instance
```

### Compute Engine Deployment

1. **Create a VM instance**
2. **Install Docker and Docker Compose**
3. **Clone repository and configure `.env`**
4. **Run with `docker-compose up -d`**
5. **Configure firewall rules** to allow port 8000
6. **Optional**: Set up nginx as reverse proxy with SSL

---

## Configuration

### Environment Variables

- `OPENAI_API_KEY` - Your OpenAI API key (required)
- `SECRET_KEY` - Secret key for JWT tokens (required)
- `PLANNER_MODEL` - AI model for planning segments (default: gpt-4o)
- `DATABASE_URL` - Database connection string (default: SQLite)

### Rate Limiting

By default, users can create 2 videos maximum. To change this, edit `MAX_VIDEOS_PER_USER` in `backend/app/main.py`:

```python
MAX_VIDEOS_PER_USER = 5  # Allow 5 videos per user
```

### Video Settings

Adjust video generation settings in `backend/app/video_service.py`:

```python
SORA_MODEL = "sora-2"  # or "sora-2-pro"
SIZE = "1280x720"      # Video resolution
```

---

## Development

### Local Development (without Docker)

1. **Install Python dependencies**

```bash
cd backend
pip install -r requirements.txt
```

2. **Set environment variables**

```bash
export OPENAI_API_KEY=your-key
export SECRET_KEY=your-secret
```

3. **Run the server**

```bash
cd backend
uvicorn app.main:app --reload
```

4. **Access at** `http://localhost:8000`

### Project Structure

```
sora-extend/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py           # FastAPI application
│   │   ├── models.py         # Database models
│   │   ├── schemas.py        # Pydantic schemas
│   │   ├── auth.py           # Authentication logic
│   │   ├── database.py       # Database configuration
│   │   └── video_service.py  # Video generation logic
│   └── requirements.txt
├── frontend/
│   ├── login.html           # Login/Register page
│   ├── dashboard.html       # Main dashboard
│   ├── styles.css           # Styles
│   ├── auth.js             # Auth JavaScript
│   └── dashboard.js        # Dashboard JavaScript
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Troubleshooting

### "No credits remaining"
Each user is limited to 2 video creations. To increase this limit, modify `MAX_VIDEOS_PER_USER` in `backend/app/main.py`.

### Video generation fails
- Check your OpenAI API key is valid and has Sora 2 access
- Check the error message in the video card
- Review logs: `docker-compose logs -f`

### Database errors
- Ensure the `data/` directory is writable
- For production, use PostgreSQL instead of SQLite

### Port already in use
Change the port in `docker-compose.yml`:
```yaml
ports:
  - "8080:8000"  # Use port 8080 instead
```

---

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

---

## License

MIT License - feel free to use this project for any purpose.

---

Generate long-form AI videos effortlessly with Sora Extend.
