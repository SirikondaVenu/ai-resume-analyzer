import json
import os
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Analysis
from ..schemas import InterviewEvaluationRequest, MatchRequest
from ..services.analysis import (
    calculate_ats, evaluate_answer, extract_contact, extract_skills, extract_text,
    generate_interview_questions, improvement_suggestions, match_job, recommend_careers,
)

router = APIRouter(prefix="/api", tags=["analysis"])
UPLOAD_DIR = os.getenv(
    "UPLOAD_DIR",
    "/tmp/uploads" if os.getenv("VERCEL") else os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads"),
)
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.get("/health")
def health():
    return {"status": "ok", "service": "AI Resume Analyzer"}


@router.get("/analyses/{analysis_id}/skills")
def get_skills(analysis_id: int, db: Session = Depends(get_db)):
    row = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return json.loads(row.extracted_skills)


@router.get("/analyses/{analysis_id}/parsed")
def get_parsed(analysis_id: int, db: Session = Depends(get_db)):
    row = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return {
        "file_name": row.file_name,
        "contact": {
            "name": row.contact_name,
            "email": row.contact_email,
            "phone": row.contact_phone,
        },
        "skills": json.loads(row.extracted_skills),
        "text": row.resume_text,
    }


def persist(db: Session, analysis: Analysis):
    db.commit()
    db.refresh(analysis)
    return analysis


@router.post("/resumes/upload")
async def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename.lower().endswith((".pdf", ".docx")):
        raise HTTPException(status_code=400, detail="Only PDF and DOCX files are supported.")
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds the 10 MB size limit.")
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    safe_name = f"{uuid.uuid4().hex}_{os.path.basename(file.filename)}"
    file_path = os.path.join(UPLOAD_DIR, safe_name)
    with open(file_path, "wb") as output:
        output.write(content)

    try:
        text = extract_text(file_path, file.filename)
    except Exception as exc:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(status_code=400, detail=str(exc))

    contact = extract_contact(text)
    skills = extract_skills(text)
    ats = calculate_ats(text, skills)
    careers = recommend_careers(skills)

    analysis = Analysis(
        file_name=file.filename,
        resume_text=text,
        extracted_skills=json.dumps(skills),
        ats_score=ats["overall"],
        career_recommendations=json.dumps(careers),
        contact_name=contact["name"],
        contact_email=contact["email"],
        contact_phone=contact["phone"],
    )
    db.add(analysis)
    persist(db, analysis)

    return {
        "analysis_id": analysis.id,
        "file_name": analysis.file_name,
        "extracted": {"text": text[:12000], "contact": contact,
                      "sections": {
                          "education": "education" in text.lower(),
                          "experience": "experience" in text.lower(),
                          "projects": "project" in text.lower(),
                          "certifications": "certif" in text.lower(),
                      }},
        "ats": ats,
        "skills": skills,
        "career_recommendations": careers,
    }


@router.get("/analyses")
def history(db: Session = Depends(get_db)):
    rows = db.query(Analysis).order_by(Analysis.created_at.desc()).all()
    result = []
    for row in rows:
        result.append({
            "id": row.id,
            "file_name": row.file_name,
            "ats_score": row.ats_score,
            "job_match": row.job_match,
            "skills": json.loads(row.extracted_skills),
            "careers": json.loads(row.career_recommendations),
            "created_at": row.created_at.isoformat() if row.created_at else None,
        })
    return result


@router.get("/analyses/{analysis_id}")
def get_analysis(analysis_id: int, db: Session = Depends(get_db)):
    row = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    skills = json.loads(row.extracted_skills)
    ats = calculate_ats(row.resume_text, skills)
    careers = json.loads(row.career_recommendations)
    return {
        "analysis_id": row.id,
        "file_name": row.file_name,
        "extracted": {
            "text": row.resume_text[:12000],
            "contact": {"name": row.contact_name, "email": row.contact_email, "phone": row.contact_phone},
        },
        "ats": ats,
        "skills": skills,
        "job_match": row.job_match,
        "career_recommendations": careers,
        "improvements": improvement_suggestions(row.resume_text, ats, skills),
        "interview_questions": generate_interview_questions(skills),
    }


@router.post("/job-match")
def job_match(payload: MatchRequest, db: Session = Depends(get_db)):
    if len(payload.job_description.strip()) < 20:
        raise HTTPException(status_code=400, detail="Please provide a more detailed job description.")
    row = db.query(Analysis).filter(Analysis.id == payload.analysis_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    result = match_job(row.resume_text, payload.job_description)
    row.job_match = result["match_percentage"]
    row.matched_skills = json.dumps(result["matched_keywords"])
    row.missing_skills = json.dumps(result["missing_keywords"])
    persist(db, row)
    return result


@router.post("/skill-gap")
def skill_gap(payload: MatchRequest, db: Session = Depends(get_db)):
    row = db.query(Analysis).filter(Analysis.id == payload.analysis_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    result = match_job(row.resume_text, payload.job_description)
    return {
        "available": extract_skills(row.resume_text)["all"],
        "matched": result["matched_keywords"],
        "missing": result["missing_keywords"],
    }


@router.get("/careers/{analysis_id}")
def careers(analysis_id: int, db: Session = Depends(get_db)):
    row = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    skills = json.loads(row.extracted_skills)
    return recommend_careers(skills)


@router.get("/improvements/{analysis_id}")
def improvements(analysis_id: int, db: Session = Depends(get_db)):
    row = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    skills = json.loads(row.extracted_skills)
    ats = calculate_ats(row.resume_text, skills)
    return improvement_suggestions(row.resume_text, ats, skills)


@router.get("/interview/questions/{analysis_id}")
def interview_questions(analysis_id: int, db: Session = Depends(get_db)):
    row = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    skills = json.loads(row.extracted_skills)
    return generate_interview_questions(skills)


@router.post("/interview/evaluate")
def interview_evaluate(payload: InterviewEvaluationRequest):
    if len(payload.answer.strip()) < 10:
        raise HTTPException(status_code=400, detail="Please provide a complete answer.")
    return evaluate_answer(payload.question, payload.answer, payload.skills)
