from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field

# New structured schemas to match your improved format
class PersonalInfo(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    location: Optional[str] = None

class EducationItem(BaseModel):
    institution: Optional[str] = None
    degree: Optional[str] = None
    field: Optional[str] = None
    start_year: Optional[str] = None
    end_year: Optional[str] = None
    gpa: Optional[str] = None
    score: Optional[str] = None
    coursework: List[str] = Field(default_factory=list)

class ExperienceItem(BaseModel):
    company: Optional[str] = None
    title: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)

class ProjectItem(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)

class Skills(BaseModel):
    technical: List[str] = Field(default_factory=list)
    soft: List[str] = Field(default_factory=list)
    tools: List[str] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)

class CertificationItem(BaseModel):
    name: Optional[str] = None
    title: Optional[str] = None
    issuer: Optional[str] = None
    date: Optional[str] = None

# Main response schema
class ParseResponse(BaseModel):
    candidate_name: Optional[str] = None
    personal_info: PersonalInfo = Field(default_factory=PersonalInfo)
    education: List[EducationItem] = Field(default_factory=list)
    experience: List[ExperienceItem] = Field(default_factory=list)
    projects: List[ProjectItem] = Field(default_factory=list)
    skills: Skills = Field(default_factory=Skills)
    certifications: List[CertificationItem] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    summary: Optional[str] = None
    raw_text: Optional[str] = None

# Legacy compatibility - keep old schema for backward compatibility
class LegacySkill(BaseModel):
    name: str
    normalized: Optional[str] = None
    confidence: Optional[float] = None

class LegacyParseResponse(BaseModel):
    candidate_name: Optional[str] = None
    emails: List[str] = Field(default_factory=list)
    phones: List[str] = Field(default_factory=list)
    skills: List[LegacySkill] = Field(default_factory=list)
    experience: List[dict] = Field(default_factory=list)
    education: List[dict] = Field(default_factory=list)
    summary: Optional[str] = None
    raw_text: Optional[str] = None


class StoredResumeResponse(ParseResponse):
    id: UUID
    organization_id: UUID
    embedding_id: str

class MatchRequest(BaseModel):
    job_description: str = Field(..., description="Full job description text")
    top_k: int = Field(5, ge=1, le=20, description="Number of top matches to return")

class MatchItem(BaseModel):
    resume_id: str
    score: float
    candidate_name: Optional[str] = None

class MatchResponse(BaseModel):
    matches: list[MatchItem]

class EmbeddingRequest(BaseModel):
    text: str

class EmbeddingResponse(BaseModel):
    embedding: list[float]
