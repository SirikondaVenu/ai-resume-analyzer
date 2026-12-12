import re
from pathlib import Path
from collections import Counter

import fitz
from docx import Document
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


DATASET_DIR = Path(__file__).resolve().parents[2] / "dataset"

DEFAULT_TECH_SKILLS = [
    "python", "java", "javascript", "typescript", "react", "angular", "vue", "node.js",
    "html", "css", "bootstrap", "tailwind", "sql", "mysql", "postgresql", "mongodb",
    "django", "flask", "fastapi", "spring", "express", "rest api", "graphql",
    "git", "github", "docker", "kubernetes", "aws", "azure", "gcp", "linux",
    "machine learning", "deep learning", "tensorflow", "pytorch", "scikit-learn",
    "pandas", "numpy", "tableau", "power bi", "excel", "data analysis",
    "data visualization", "spark", "hadoop", "devops", "ci/cd", "firebase",
]

SOFT_SKILLS = [
    "communication", "leadership", "teamwork", "problem solving", "adaptability",
    "time management", "critical thinking", "collaboration", "presentation",
    "analytical thinking", "project management",
]

JOB_ROLES = {
    "Python Developer": {"python", "django", "flask", "fastapi", "sql", "git"},
    "Java Developer": {"java", "spring", "sql", "git", "rest api"},
    "Full Stack Developer": {"javascript", "html", "css", "react", "node.js", "sql", "git"},
    "Data Analyst": {"sql", "excel", "tableau", "power bi", "python", "data analysis"},
    "Data Scientist": {"python", "machine learning", "pandas", "numpy", "scikit-learn", "sql"},
    "AI Engineer": {"python", "machine learning", "deep learning", "tensorflow", "pytorch", "nlp"},
    "Machine Learning Engineer": {"python", "machine learning", "tensorflow", "pytorch", "scikit-learn", "docker"},
    "Software Engineer": {"python", "java", "javascript", "git", "sql", "rest api"},
    "Web Developer": {"html", "css", "javascript", "react", "bootstrap", "git"},
    "Cloud Engineer": {"aws", "azure", "gcp", "docker", "kubernetes", "linux", "devops"},
}


def load_skills():
    technical = list(DEFAULT_TECH_SKILLS)
    soft = list(SOFT_SKILLS)
    role_skills = dict(JOB_ROLES)
    try:
        if (DATASET_DIR / "technical_skills.txt").exists():
            technical = [x.strip().lower() for x in (DATASET_DIR / "technical_skills.txt").read_text().splitlines() if x.strip()]
        if (DATASET_DIR / "soft_skills.txt").exists():
            soft = [x.strip().lower() for x in (DATASET_DIR / "soft_skills.txt").read_text().splitlines() if x.strip()]
    except Exception:
        pass
    return technical, soft, role_skills


def clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^a-zA-Z0-9+#./ -]", " ", text)
    return text.lower().strip()


def extract_text(file_path: str, file_name: str) -> str:
    if file_name.lower().endswith(".pdf"):
        text_parts = []
        with fitz.open(file_path) as pdf:
            for page in pdf:
                text_parts.append(page.get_text())
        text = "\n".join(text_parts)
        if len(text.strip()) < 40:
            raise ValueError("This PDF appears to be scanned or contains no readable text.")
        return text
    if file_name.lower().endswith(".docx"):
        doc = Document(file_path)
        parts = [p.text for p in doc.paragraphs]
        parts += [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
        text = "\n".join(parts)
        if len(text.strip()) < 40:
            raise ValueError("The DOCX does not contain enough readable text.")
        return text
    raise ValueError("Only PDF and DOCX files are supported.")


def extract_contact(text: str):
    email_match = re.search(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", text, re.I)
    phone_match = re.search(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}", text)
    name = None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines:
        candidate = re.sub(r"[^A-Za-z .'’-]", "", lines[0]).strip()
        if 2 <= len(candidate) <= 60:
            name = candidate
    return {
        "name": name,
        "email": email_match.group(0) if email_match else None,
        "phone": phone_match.group(0).strip() if phone_match else None,
    }


def extract_skills(text: str):
    technical, soft, _ = load_skills()
    normalized = clean_text(text)
    found_technical = []
    found_soft = []
    for skill in technical:
        pattern = r"(?<![a-z0-9])" + re.escape(skill).replace(r"\+", r"\+") + r"(?![a-z0-9])"
        if re.search(pattern, normalized):
            found_technical.append(skill)
    for skill in soft:
        pattern = r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])"
        if re.search(pattern, normalized):
            found_soft.append(skill)
    return {"technical": sorted(set(found_technical)), "soft": sorted(set(found_soft)),
            "all": sorted(set(found_technical + found_soft))}


def section_present(text: str, names):
    normalized = clean_text(text)
    return any(re.search(r"\b" + re.escape(name) + r"\b", normalized) for name in names)


def calculate_ats(text: str, skills: dict):
    normalized = clean_text(text)
    contact = extract_contact(text)
    categories = {}

    contact_score = (35 if contact["email"] else 0) + (35 if contact["phone"] else 0) + (30 if contact["name"] else 0)
    categories["Contact Information"] = round(contact_score)
    categories["Education"] = 100 if section_present(normalized, ["education", "degree", "bachelor", "master", "university", "college"]) else 35
    skill_count = len(skills["all"])
    categories["Skills"] = min(100, skill_count * 10)
    categories["Experience"] = 100 if section_present(normalized, ["experience", "employment", "work history", "internship"]) else 35
    categories["Projects"] = 100 if section_present(normalized, ["projects", "project"]) else 30
    categories["Certifications"] = 100 if section_present(normalized, ["certification", "certifications", "certificate"]) else 40
    categories["Structure"] = 100 if len(normalized) >= 300 and len(normalized.split()) >= 80 else 55

    overall = round(sum(categories.values()) / len(categories))
    strengths = [name for name, score in categories.items() if score >= 80]
    weaknesses = [name for name, score in categories.items() if score < 60]
    suggestions = []
    if weaknesses:
        for name in weaknesses:
            if name == "Contact Information":
                suggestions.append("Add a professional email address and phone number.")
            elif name == "Education":
                suggestions.append("Add a clearly labeled education section with degrees or institutions.")
            elif name == "Skills":
                suggestions.append("Add a dedicated skills section with role-relevant technologies.")
            elif name == "Experience":
                suggestions.append("Describe work experience using measurable responsibilities and outcomes.")
            elif name == "Projects":
                suggestions.append("Add projects with technologies used and your contribution.")
            elif name == "Certifications":
                suggestions.append("Include relevant certifications or completed professional courses.")
            elif name == "Structure":
                suggestions.append("Expand the resume and use clear, consistently labeled sections.")
    if not weaknesses:
        suggestions.append("Keep formatting simple and continue tailoring keywords to each job.")

    return {"overall": overall, "categories": categories, "strengths": strengths,
            "weaknesses": weaknesses, "suggestions": suggestions}


def extract_job_keywords(job_description: str):
    _, _, _ = load_skills()
    technical, soft, _ = load_skills()
    normalized = clean_text(job_description)
    keywords = []
    for skill in technical + soft:
        if re.search(r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])", normalized):
            keywords.append(skill)
    return sorted(set(keywords))


def match_job(resume_text: str, job_description: str):
    resume_skills = extract_skills(resume_text)["all"]
    job_keywords = extract_job_keywords(job_description)

    resume_clean = clean_text(resume_text)
    job_clean = clean_text(job_description)
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1)
    matrix = vectorizer.fit_transform([resume_clean, job_clean])
    cosine = float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0])
    keyword_match = len(set(resume_skills).intersection(job_keywords))
    keyword_score = keyword_match / len(job_keywords) if job_keywords else 0
    percentage = round((0.65 * keyword_score + 0.35 * cosine) * 100)
    percentage = max(0, min(100, percentage))

    matched = sorted(set(resume_skills).intersection(job_keywords))
    missing = sorted(set(job_keywords).difference(resume_skills))
    return {"match_percentage": percentage, "matched_keywords": matched,
            "missing_keywords": missing, "cosine_similarity": round(cosine, 3)}


def recommend_careers(skills: dict):
    _, _, role_skills = load_skills()
    available = set(skills["all"])
    recommendations = []
    for role, required in role_skills.items():
        overlap = available.intersection(required)
        score = round(len(overlap) / len(required) * 100)
        if overlap:
            missing = sorted(required - available)
            recommendations.append({
                "role": role,
                "score": score,
                "matched_skills": sorted(overlap),
                "missing_skills": missing,
                "reason": f"{len(overlap)} of {len(required)} role skills are present in the resume.",
            })
    return sorted(recommendations, key=lambda x: x["score"], reverse=True)[:6]


def improvement_suggestions(text: str, ats: dict, skills: dict):
    suggestions = []
    if ats["categories"]["Skills"] < 70:
        suggestions.append({
            "section": "Skills",
            "recommendation": "Create a dedicated, role-specific skills section.",
            "example": "Skills: Python, SQL, FastAPI, Git",
        })
    suggestions.append({
        "section": "Professional Summary",
        "recommendation": "Summarize only technologies and experience that are clearly supported by the resume.",
        "example": "Software professional with experience in [verified skill/technology] and [verified domain].",
    })
    suggestions.append({
        "section": "Experience",
        "recommendation": "Use action verbs and quantify outcomes only where the source information supports it.",
        "example": "Developed [project or responsibility] using [verified technology], resulting in [verified outcome].",
    })
    suggestions.append({
        "section": "Formatting",
        "recommendation": "Use standard section headings, no text boxes, and readable fonts.",
        "example": "Education | Experience | Skills | Projects | Certifications",
    })
    return suggestions


def generate_interview_questions(skills: dict, limit: int = 8):
    technical = skills["technical"][:6]
    questions = []
    for skill in technical:
        questions.append({
            "type": "technical",
            "question": f"Explain a real use case for {skill.title()} and describe a challenge you have addressed with it.",
            "skill": skill,
        })
    questions.extend([
        {"type": "hr", "question": "Tell me about a challenging project from your resume.", "skill": "project"},
        {"type": "hr", "question": "How do you handle conflicting priorities and deadlines?", "skill": "time management"},
    ])
    return questions[:limit]


def evaluate_answer(question: str, answer: str, skills: list):
    answer_clean = clean_text(answer)
    words = [w for w in re.findall(r"[a-z0-9+#]+", answer_clean) if len(w) > 2]
    matched = [skill for skill in skills if skill in answer_clean]
    word_count = len(words)
    relevance = min(100, word_count * 4)
    clarity = 100 if 20 <= word_count <= 180 else max(25, 100 - abs(80 - word_count))
    coverage = round(len(matched) / len(skills) * 100) if skills else (100 if word_count >= 20 else 40)
    overall = round(relevance * 0.35 + clarity * 0.35 + coverage * 0.30)
    improvements = []
    if word_count < 20:
        improvements.append("Provide a more complete answer with context, actions, and a result.")
    if coverage < 50:
        improvements.append("Include relevant technologies or concepts mentioned in the question.")
    if clarity < 70:
        improvements.append("Structure the answer using context, action, and outcome.")
    return {"overall": overall, "relevance": round(relevance),
            "clarity": round(clarity), "keyword_coverage": coverage,
            "matched_keywords": matched, "suggestions": improvements or ["Strong answer; keep it concise and example-based."]}
