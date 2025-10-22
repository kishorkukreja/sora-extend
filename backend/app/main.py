from fastapi import FastAPI, Depends, HTTPException, status, BackgroundTasks
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pathlib import Path
import os

from .database import engine, get_db, Base
from .models import User, Video
from .schemas import (
    UserCreate, UserLogin, UserResponse, Token,
    VideoCreate, VideoResponse, VideoListResponse
)
from .auth import (
    get_password_hash, authenticate_user,
    create_access_token, get_current_user
)
from .video_service import generate_extended_video

# Create database tables
Base.metadata.create_all(bind=engine)

# Initialize FastAPI app
app = FastAPI(
    title="Sora Extend API",
    description="Create extended Sora videos beyond the 12-second limit",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend static files
FRONTEND_DIR = Path(__file__).parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

# Rate limiting: 2 videos per user
MAX_VIDEOS_PER_USER = 2

# Health check
@app.get("/")
async def root():
    return {"message": "Sora Extend API", "status": "running"}

# Serve frontend pages
@app.get("/login")
async def login_page():
    return FileResponse(FRONTEND_DIR / "login.html")

@app.get("/dashboard")
async def dashboard_page():
    return FileResponse(FRONTEND_DIR / "dashboard.html")

# Authentication endpoints
@app.post("/api/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register a new user."""
    # Check if user exists
    existing_user = db.query(User).filter(
        (User.email == user_data.email) | (User.username == user_data.username)
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email or username already registered"
        )

    # Create new user
    hashed_password = get_password_hash(user_data.password)
    new_user = User(
        email=user_data.email,
        username=user_data.username,
        hashed_password=hashed_password
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user

@app.post("/api/auth/login", response_model=Token)
async def login(user_data: UserLogin, db: Session = Depends(get_db)):
    """Login and get access token."""
    user = authenticate_user(db, user_data.email, user_data.password)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )

    # Create access token
    access_token = create_access_token(data={"sub": user.id})

    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/api/auth/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Get current user info."""
    return current_user

# Video endpoints
@app.get("/api/videos", response_model=VideoListResponse)
async def list_videos(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all videos for current user."""
    videos = db.query(Video).filter(Video.user_id == current_user.id).order_by(
        Video.created_at.desc()
    ).all()

    video_count = len(videos)
    remaining_credits = MAX_VIDEOS_PER_USER - video_count

    return {
        "videos": videos,
        "total": video_count,
        "remaining_credits": max(0, remaining_credits)
    }

@app.post("/api/videos", response_model=VideoResponse, status_code=status.HTTP_201_CREATED)
async def create_video(
    video_data: VideoCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new video generation job."""
    # Check rate limit
    video_count = db.query(Video).filter(Video.user_id == current_user.id).count()

    if video_count >= MAX_VIDEOS_PER_USER:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Maximum of {MAX_VIDEOS_PER_USER} videos per user reached"
        )

    # Validate input
    if video_data.seconds_per_segment not in [4, 8, 12]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="seconds_per_segment must be 4, 8, or 12"
        )

    if video_data.num_generations < 1 or video_data.num_generations > 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="num_generations must be between 1 and 10"
        )

    # Create video record
    new_video = Video(
        user_id=current_user.id,
        base_prompt=video_data.base_prompt,
        seconds_per_segment=video_data.seconds_per_segment,
        num_generations=video_data.num_generations,
        status="queued",
        progress=0
    )

    db.add(new_video)
    db.commit()
    db.refresh(new_video)

    # Start background task for video generation
    background_tasks.add_task(generate_extended_video, new_video.id, db)

    return new_video

@app.get("/api/videos/{video_id}", response_model=VideoResponse)
async def get_video(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get video details and status."""
    video = db.query(Video).filter(
        Video.id == video_id,
        Video.user_id == current_user.id
    ).first()

    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )

    return video

@app.get("/api/videos/{video_id}/download")
async def download_video(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Download completed video file."""
    video = db.query(Video).filter(
        Video.id == video_id,
        Video.user_id == current_user.id
    ).first()

    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )

    if video.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Video is not ready for download"
        )

    if not video.video_path or not Path(video.video_path).exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video file not found"
        )

    return FileResponse(
        video.video_path,
        media_type="video/mp4",
        filename=f"sora_extended_{video_id}.mp4"
    )

@app.delete("/api/videos/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_video(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a video."""
    video = db.query(Video).filter(
        Video.id == video_id,
        Video.user_id == current_user.id
    ).first()

    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )

    # Delete files if they exist
    if video.video_path:
        video_path = Path(video.video_path)
        if video_path.exists():
            # Delete entire video directory
            import shutil
            shutil.rmtree(video_path.parent, ignore_errors=True)

    # Delete from database
    db.delete(video)
    db.commit()

    return None

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
