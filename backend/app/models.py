from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship to videos
    videos = relationship("Video", back_populates="owner")

class Video(Base):
    __tablename__ = "videos"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    # Video details
    base_prompt = Column(Text, nullable=False)
    seconds_per_segment = Column(Integer, nullable=False)
    num_generations = Column(Integer, nullable=False)

    # Status: queued, processing, completed, failed
    status = Column(String, default="queued")
    progress = Column(Integer, default=0)  # 0-100
    error_message = Column(Text, nullable=True)

    # Metadata
    segments_plan = Column(JSON, nullable=True)  # Store the AI-planned segments
    video_path = Column(String, nullable=True)  # Path to final video
    segment_paths = Column(JSON, nullable=True)  # Paths to individual segments

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    # Relationship to user
    owner = relationship("User", back_populates="videos")
