from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProfileInput(BaseModel):
    student_name: str = Field(default="Student", min_length=1, max_length=100)
    university: str = Field(default="VIT Vellore", min_length=1, max_length=150)
    degree_year: str = Field(default="", max_length=80)
    interests: list[str] = Field(default_factory=list, max_length=20)
    skills: list[str] = Field(default_factory=list, max_length=30)
    location: str = Field(default="Vellore, India", max_length=150)
    open_to_remote: bool = True
    team_size: str | None = Field(default=None, max_length=30)
    participation_mode: str = Field(default="Any", pattern="^(Any|Online|In person|Hybrid)$")
    search_window_days: int = Field(default=60, ge=1, le=365)


class ProfileOut(ProfileInput):
    model_config = ConfigDict(from_attributes=True)

    updated_at: datetime | None = None
    id: int


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    organizer: str | None
    url: str
    source_id: str
    source_name: str
    sources: list[dict] = Field(default_factory=list)
    start_at: datetime | None
    end_at: datetime | None
    registration_deadline: datetime | None
    location: str | None
    event_format: str
    eligibility: str
    eligibility_label: str = "UNCLEAR"
    eligibility_reason: str = "Eligibility not specified."
    event_type: str
    registration_url: str | None = None
    registration_status: str = "UNVERIFIED"
    verification_status: str = "UNVERIFIED"
    verification_reason: str = "Registration status has not been verified yet."
    team_size: str | None = None
    registration_fee: str | None = None
    prize_pool: str | None = None
    tags: list[str]
    relevance_score: int
    match_reason: str
    is_saved: bool
    source_verified: bool
    discovered_at: datetime
    retrieved_at: datetime | None = None


class SaveEventInput(BaseModel):
    saved: bool


class DiscoveryInput(BaseModel):
    query: str | None = Field(default=None, max_length=200)
    profile_id: int | None = Field(default=None, ge=1)
    search_window_days: int | None = Field(default=None, ge=1, le=365)


class SourceStatus(BaseModel):
    source_id: str
    source_name: str
    status: str
    found: int = 0
    message: str | None = None
    retrieved_at: datetime | None = None


class DiscoveryOut(BaseModel):
    events: list[EventOut]
    sources: list[SourceStatus]
    discovered_count: int
    message: str
    run_id: str | None = None
    status: str = "completed"
    stage: str = "completed"
    progress: int = 100
    tinyfish_runs: list[str] = Field(default_factory=list)
    usage: dict = Field(default_factory=dict)


class DiscoveryAccepted(BaseModel):
    run_id: str
    status: str
    stage: str
    progress: int
    message: str
