from sqlalchemy import Column, DateTime, Float, Integer, String, Text
from sqlalchemy.sql import func
from .database import Base


class Analysis(Base):
    __tablename__ = "analyses"

    id = Column(Integer, primary_key=True, index=True)
    file_name = Column(String(255), nullable=True)
    resume_text = Column(Text, nullable=False)
    extracted_skills = Column(Text, default="[]")
    ats_score = Column(Float, default=0)
    job_match = Column(Float, default=0)
    matched_skills = Column(Text, default="[]")
    missing_skills = Column(Text, default="[]")
    career_recommendations = Column(Text, default="[]")
    contact_name = Column(String(255), nullable=True)
    contact_email = Column(String(255), nullable=True)
    contact_phone = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
