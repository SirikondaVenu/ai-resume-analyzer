from typing import List, Optional
from pydantic import BaseModel


class UploadResponse(BaseModel):
    analysis_id: int
    file_name: str
    extracted: dict
    ats: dict
    skills: dict
    career_recommendations: List[dict]


class MatchRequest(BaseModel):
    analysis_id: int
    job_description: str


class InterviewEvaluationRequest(BaseModel):
    question: str
    answer: str
    skills: Optional[List[str]] = []
