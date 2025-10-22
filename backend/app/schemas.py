from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime

# User schemas
class UserCreate(BaseModel):
    email: EmailStr
    username: str
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    email: str
    username: str
    created_at: datetime

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

# Video schemas
class VideoCreate(BaseModel):
    base_prompt: str
    seconds_per_segment: int = 8
    num_generations: int = 2

class VideoResponse(BaseModel):
    id: int
    base_prompt: str
    seconds_per_segment: int
    num_generations: int
    status: str
    progress: int
    error_message: Optional[str] = None
    segments_plan: Optional[List] = None
    video_path: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class VideoListResponse(BaseModel):
    videos: List[VideoResponse]
    total: int
    remaining_credits: int
