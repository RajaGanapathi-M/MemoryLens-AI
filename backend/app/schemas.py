from datetime import datetime
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_verified: bool
    cloud_ai_consent: bool
    gps_consent: bool
    face_consent: bool

    model_config = {"from_attributes": True}


class ConsentRequest(BaseModel):
    cloud_ai: bool = False
    gps: bool = False
    face_grouping: bool = False


class AlbumCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    style: str = "family_album"
    language: str = "en"


class AlbumResponse(BaseModel):
    id: str
    title: str
    description: str
    style: str
    language: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MediaResponse(BaseModel):
    id: str
    filename: str
    media_type: str
    size_bytes: int
    original_timestamp: datetime | None
    estimated_timestamp: datetime | None
    timestamp_source: str
    latitude: float | None
    longitude: float | None
    location_source: str
    confidence: int
    review_status: str
    caption: str
    ocr_text: str = ""
    thumbnail_key: str | None

    model_config = {"from_attributes": True}


class MediaCorrection(BaseModel):
    original_timestamp: datetime | None = None
    latitude: float | None = None
    longitude: float | None = None
    caption: str | None = None
    review_status: str = "user_confirmed"


class JobResponse(BaseModel):
    id: str
    stage: str
    status: str
    progress: int
    message: str
    error: str

    model_config = {"from_attributes": True}
