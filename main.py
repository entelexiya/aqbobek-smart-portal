from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import random
from dotenv import load_dotenv

# Загружаем ключи из .env (в корне проекта выше)
load_dotenv(dotenv_path="../.env")

from api.analytics import process_analytics_request, PredictRequest
from api.schedule_rebalance import (
    RebalanceRequest,
    ValidationRequest,
    rebalance_class_schedule,
    validate_schedule_application,
)
from api.schedule_solver import generate_optimal_schedule
from api.teacher_analytics import (
    scan_all_student_risks,
    generate_weekly_digest,
    generate_teacher_report,
    DigestRequest,
    ReportRequest,
)

app = FastAPI(title="Aqbobek Smart Engine")

# Allow React app to query this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В продакшене лучше указать ["http://localhost:5173"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"status": "Engine is running"}

@app.get("/api/bilim-mock/grades/{student_id}")
def get_mock_grades(student_id: str):
    """Эмулятор ответа от сторонней системы оценок"""
    subjects = ["Математика", "Физика", "Информатика", "История"]
    grades = []
    
    for _ in range(10):
        grades.append({
            "subject": random.choice(subjects),
            "score": random.randint(60, 100),
            "topic": f"Тема {random.randint(1, 10)}"
        })
    
    return {"student_id": student_id, "grades": grades}

from pydantic import BaseModel
from typing import Optional

class GenerateRequest(BaseModel):
    absent_teacher: Optional[str] = None

@app.post("/api/schedule/generate")
def generate_schedule(req: GenerateRequest = None):
    """Алгоритм генерации бесконфликтного расписания через OR-Tools"""
    absent_teacher = req.absent_teacher if req else None
    return generate_optimal_schedule(absent_teacher)

@app.post("/api/schedule/rebalance")
def rebalance_schedule(req: RebalanceRequest):
    return rebalance_class_schedule(req.class_code)


@app.post("/api/schedule/validate-application")
def validate_schedule(req: ValidationRequest):
    return validate_schedule_application(req.class_code, req.proposed_changes)

@app.post("/api/analytics/predict")
def predict_risks(request: PredictRequest):
    """
    Гибридный модуль Аналитики (Scikit-learn/Numpy + RAG + Gemini)
    Высчитывает градиент успеваемости и передает инсайты в LLM для эмпатичного ответа.
    """
    return process_analytics_request(request)

# ======================== НОВЫЕ ЭНДПОИНТЫ ========================

@app.get("/api/analytics/class-risks")
def get_class_risks(class_codes: Optional[str] = None):
    """
    Сканирует ВСЕХ учеников, считает slope успеваемости,
    возвращает список рисковых для TeacherDashboard.
    """
    parsed_codes = [code.strip() for code in class_codes.split(",") if code.strip()] if class_codes else None
    return scan_all_student_risks(parsed_codes)

@app.post("/api/analytics/weekly-digest")
def get_weekly_digest(req: DigestRequest):
    """
    AI-дайджест для родителя: анализ оценок + Gemini-генерация выжимки.
    """
    return generate_weekly_digest(req.student_id)

@app.post("/api/analytics/teacher-report")
def get_teacher_report(req: ReportRequest):
    """
    Генерация текстового отчёта об успеваемости класса через AI за 1 клик.
    """
    return generate_teacher_report(req.class_code)

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
