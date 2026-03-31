"""
Модуль аналитики для Учителя и Родителя.
Добавляет три ключевых эндпоинта:
1. /api/analytics/class-risks — сканирует ВСЕХ студентов и возвращает рисковых с BKT
2. /api/analytics/weekly-digest — AI-дайджест для родителя о ребёнке
3. /api/analytics/teacher-report — генерация текстового отчёта за 1 клик
"""

import os
import numpy as np
from pydantic import BaseModel
from typing import List, Optional
from supabase import create_client, Client

from .analytics import calculate_bkt_mastery

# We dynamically import genai inside the functions to use the new SDK

SUPABASE_URL = os.getenv("VITE_SUPABASE_URL")
SUPABASE_KEY = os.getenv("VITE_SUPABASE_ANON_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY) if SUPABASE_URL and SUPABASE_KEY else None


def scan_all_student_risks(class_codes: Optional[List[str]] = None):
    """
    Сканирует ВСЕХ учеников в базе, считает BKT probability по каждому предмету,
    и возвращает список рисковых студентов.
    Используется TeacherDashboard.
    """
    if not supabase:
        return _mock_risks()

    try:
        # 1. Получаем всех студентов
        students_query = supabase.table("profiles").select("id, full_name, class_group").eq("role", "STUDENT")
        if class_codes:
            students_query = students_query.in_("class_group", class_codes)
        students_res = students_query.execute()
        students = students_res.data or []

        if not students:
            return _mock_risks()

        # 2. Получаем ВСЕ оценки одним запросом
        grades_res = supabase.table("grades").select("student_id, subject, score, max_score").order("created_at").execute()
        all_grades = grades_res.data or []

        if not all_grades:
            return _mock_risks()

        # 3. Группируем: student_id -> subject -> [scores limit 100]
        student_grades = {}
        for g in all_grades:
            sid = g["student_id"]
            subj = g["subject"]
            max_s = g.get("max_score") or 100
            score_norm = (g["score"] / max_s) * 100

            if sid not in student_grades:
                student_grades[sid] = {}
            if subj not in student_grades[sid]:
                student_grades[sid][subj] = []
            student_grades[sid][subj].append(score_norm)

        # 4. Считаем BKT для каждого ученика по каждому предмету
        risk_students = []
        for student in students:
            sid = student["id"]
            if sid not in student_grades:
                continue

            worst_prob = 1.0
            worst_subject = None
            worst_avg = 0

            for subject, scores in student_grades[sid].items():
                if len(scores) < 2:
                    continue
                prob = calculate_bkt_mastery(scores)
                if prob < worst_prob:
                    worst_prob = prob
                    worst_subject = subject
                    worst_avg = int(np.mean(scores))

            # Если вероятность усвоения ниже 50%, бьем тревогу
            if worst_prob < 0.50 and worst_subject:
                risk_students.append({
                    "student_id": sid,
                    "full_name": student["full_name"],
                    "class_group": student.get("class_group", "—"),
                    "risk_subject": worst_subject,
                    "trend_slope": round(worst_prob * 100, 1), # Переиспользуем поле для фронта (там % BKT)
                    "current_average": worst_avg,
                    "risk_level": "HIGH" if worst_prob < 0.3 else "MEDIUM",
                })

        # Сортируем по степени риска (чем меньше вероятность, тем выше в списке)
        risk_students.sort(key=lambda x: x["trend_slope"])

        return {
            "total_students_scanned": len(students),
            "total_at_risk": len(risk_students),
            "risk_students": risk_students[:20],  # топ-20
        }
    except Exception as e:
        print(f"scan_all_student_risks error: {e}")
        return _mock_risks()


def _mock_risks():
    """Fallback данные для демо, если БД пустая."""
    return {
        "total_students_scanned": 142,
        "total_at_risk": 3,
        "risk_students": [
            {
                "student_id": "demo-1",
                "full_name": "Нурахмет Т.",
                "class_group": "11 \"А\"",
                "risk_subject": "Физика",
                "trend_slope": 23.5, # BKT %
                "current_average": 62,
                "risk_level": "HIGH",
            },
            {
                "student_id": "demo-2",
                "full_name": "Аружан С.",
                "class_group": "10 \"Б\"",
                "risk_subject": "Математика",
                "trend_slope": 45.1,
                "current_average": 71,
                "risk_level": "MEDIUM",
            },
            {
                "student_id": "demo-3",
                "full_name": "Дамир К.",
                "class_group": "11 \"Б\"",
                "risk_subject": "История",
                "trend_slope": 49.8,
                "current_average": 68,
                "risk_level": "MEDIUM",
            },
        ],
    }


class DigestRequest(BaseModel):
    student_id: str


class ReportRequest(BaseModel):
    class_code: Optional[str] = None


def generate_weekly_digest(student_id: str) -> dict:
    """
    Генерирует AI-дайджест для родителя.
    Анализирует BKT вероятности.
    """
    grades_dict = {}
    student_name = "Ваш ребёнок"

    if supabase:
        try:
            profile_res = supabase.table("profiles").select("full_name").eq("id", student_id).single().execute()
            if profile_res.data:
                student_name = profile_res.data["full_name"]

            grades_res = supabase.table("grades").select("subject, score").eq("student_id", student_id).order("created_at").execute()
            for g in (grades_res.data or []):
                subj = g["subject"]
                if subj not in grades_dict:
                    grades_dict[subj] = []
                grades_dict[subj].append(g["score"])
        except Exception as e:
            print(f"Digest DB error: {e}")

    if not grades_dict:
        grades_dict = {
            "Математика": [85, 87, 90, 88],
            "Физика": [80, 75, 65, 55],
            "Информатика": [90, 95, 92, 98],
        }

    analysis_lines = []
    alerts_count = 0
    overall_avg = 0
    total_scores = 0

    for subject, scores in grades_dict.items():
        avg = int(np.mean(scores))
        overall_avg += sum(scores)
        total_scores += len(scores)
        mastery_prob = calculate_bkt_mastery(scores)

        if mastery_prob < 0.5:
            analysis_lines.append(f"⚠️ {subject}: средний балл {avg}, ВЕРОЯТНОСТЬ УСВОЕНИЯ КРИТИЧЕСКАЯ ({int(mastery_prob*100)}%)")
            alerts_count += 1
        elif mastery_prob > 0.8:
            analysis_lines.append(f"✅ {subject}: средний балл {avg}, ОТЛИЧНОЕ УСВОЕНИЕ ({int(mastery_prob*100)}%)")
        else:
            analysis_lines.append(f"📊 {subject}: средний балл {avg}, усвоение в норме ({int(mastery_prob*100)}%)")

    overall_avg = round(overall_avg / total_scores) if total_scores > 0 else 0
    analysis_text = "\n".join(analysis_lines)

    prompt = (
        f"Ты — ИИ-ассистент школьного портала Aqbobek Lyceum.\n"
        f"Напиши краткую (3-5 предложений) еженедельную выжимку для родителя ученика {student_name}.\n"
        f"Данные математического анализа BKT (вероятность усвоения предмета):\n{analysis_text}\n\n"
        f"Тон: успокаивающий, конструктивный. Без сухих графиков."
    )

    try:
        from google import genai
        client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=prompt,
        )
        digest_text = response.text
    except Exception as e:
        digest_text = f"Стабильно. Средний балл: {overall_avg}."

    return {
        "student_name": student_name,
        "overall_average": overall_avg,
        "alerts_count": alerts_count,
        "digest_text": digest_text,
        "subject_analysis": analysis_lines,
    }

def generate_teacher_report(class_code: str = None) -> dict:
    """Отчет по BKT вероятностям класса"""
    students_data = []

    if supabase:
        try:
            query = supabase.table("profiles").select("id, full_name, class_group").eq("role", "STUDENT")
            if class_code:
                query = query.eq("class_group", class_code)
            students_res = query.limit(50).execute()
            students = students_res.data or []

            grades_res = supabase.table("grades").select("student_id, subject, score").order("created_at").execute()
            all_grades = grades_res.data or []

            grade_map = {}
            for g in all_grades:
                sid = g["student_id"]
                if sid not in grade_map:
                    grade_map[sid] = []
                grade_map[sid].append(g)

            for st in students:
                sg = grade_map.get(st["id"], [])
                if sg:
                    avg = round(sum(g["score"] for g in sg) / len(sg))
                    subjects = {}
                    for g in sg:
                        if g["subject"] not in subjects:
                            subjects[g["subject"]] = []
                        subjects[g["subject"]].append(g["score"])

                    bkt_probs = {subj: round(calculate_bkt_mastery(scores)*100, 1) for subj, scores in subjects.items() if len(scores) >= 2}
                else:
                    avg = 0
                    bkt_probs = {}

                students_data.append({
                    "name": st["full_name"],
                    "class": st.get("class_group", "—"),
                    "average": avg,
                    "mastery_probs": bkt_probs,
                })
        except Exception as e:
            print(f"Report DB error: {e}")

    if not students_data:
        students_data = [
            {"name": "Алан Т.", "class": "11 \"А\"", "average": 88, "mastery_probs": {"Математика": 87.2, "Физика": 25.5}},
            {"name": "Нурахмет Т.", "class": "11 \"А\"", "average": 75, "mastery_probs": {"Физика": 15.2, "Информатика": 92.0}},
        ]

    data_summary = "\n".join(
        f"- {s['name']} ({s['class']}): ср. балл {s['average']}, BKT вероятность освоения: {s['mastery_probs']}"
        for s in students_data
    )

    prompt = (
        f"Сгенерируй профессиональный отчёт по Байесовским метрикам успеваемости класса {class_code or ''}.\n"
        f"Данные:\n{data_summary}\n\n"
        f"Ответь в Markdown. Дай конкретные рекомендации."
    )

    try:
        from google import genai
        client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=prompt,
        )
        report_text = response.text
    except Exception as e:
        report_text = "Ошибка генерации отчета."

    return {
        "class_code": class_code or "Все классы",
        "students_count": len(students_data),
        "report_markdown": report_text,
    }
