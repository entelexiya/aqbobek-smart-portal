import os
import random
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv(dotenv_path="../.env")

# Supabase Initialization
SUPABASE_URL = os.getenv("VITE_SUPABASE_URL")
SUPABASE_KEY = os.getenv("VITE_SUPABASE_ANON_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    print("❌ Ошибка: Не найдены ключи Supabase (VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY).")
    exit(1)

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

SUBJECTS = ["Математика", "Физика", "Информатика", "История"]

SCORE_PATTERNS = {
    "Excellent": [95, 92, 98, 100, 95, 96],
    "Good": [85, 88, 82, 90, 85, 87],
    "Struggling": [65, 60, 70, 75, 72, 80],
    "Crisis": [85, 75, 60, 50, 40, 35] 
}

TOPICS = {
    "Математика": ["Дроби", "Уравнения", "Функции", "Алгебра", "Геометрия", "Тригонометрия"],
    "Физика": ["Кинематика", "Динамика", "Оптика", "Термодинамика", "Электричество", "Магнетизм"],
    "Информатика": ["Основы ПК", "Алгоритмы", "Python Основы", "Циклы", "Массивы", "ООП"],
    "История": ["Древний мир", "Средние века", "Новое время", "XX век", "История РК", "Современность"]
}

def generate_sql():
    print("🚀 Генерация SQL-скрипта для обхода RLS...")
    
    try:
        res = supabase.table("profiles").select("id, full_name").eq("role", "STUDENT").execute()
        students = res.data
        if not students:
            print("⚠️ Нет студентов в базе данных.")
            return
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return

    sql_statements = [
        "-- ЭТОТ СКРИПТ НУЖНО ЗАПУСТИТЬ В SUPABASE SQL EDITOR, ЧТОБЫ ОБОЙТИ RLS",
        "BEGIN;"
    ]

    for idx, student in enumerate(students):
        student_id = student["id"]
        
        sql_statements.append(f"DELETE FROM public.grades WHERE student_id = '{student_id}';")
        sql_statements.append(f"DELETE FROM public.achievements WHERE student_id = '{student_id}';")

        for subj in SUBJECTS:
            if idx % 3 == 0 and subj == "Физика":
                pattern_name = "Crisis"
            elif idx % 4 == 0 and subj == "Математика":
                pattern_name = "Struggling"
            elif idx % 2 == 0:
                pattern_name = random.choice(["Excellent", "Good"])
            else:
                pattern_name = random.choice(["Good", "Struggling"])
            
            pattern_scores = SCORE_PATTERNS[pattern_name]
            topics = TOPICS[subj]
            
            for i, score in enumerate(pattern_scores):
                noise = random.randint(-5, 5) if score > 50 else random.randint(-2, 2)
                final_score = max(0, min(100, score + noise))
                topic = topics[i % len(topics)]
                
                sql_statements.append(
                    f"INSERT INTO public.grades (student_id, subject, score, topic) VALUES "
                    f"('{student_id}', '{subj}', {final_score}, '{topic}');"
                )
        
        if idx % 2 == 0:
            sql_statements.append(f"INSERT INTO public.achievements (student_id, title, icon) VALUES ('{student_id}', 'Math Genius', '🧠');")
        if idx % 3 == 0:
            sql_statements.append(f"INSERT INTO public.achievements (student_id, title, icon) VALUES ('{student_id}', 'Hackathon Winner', '🏆');")
        if idx % 5 == 0:
            sql_statements.append(f"INSERT INTO public.achievements (student_id, title, icon) VALUES ('{student_id}', 'Code Ninja', '🥷');")

    sql_statements.append("COMMIT;")

    with open("../seed_bkt_generated.sql", "w", encoding="utf-8") as f:
        f.write("\n".join(sql_statements))
    
    print(f"✅ Успешно сгенерирован файл: seed_bkt_generated.sql (в корне проекта).")
    print("➡️ Перейдите в Supabase -> SQL Editor, скопируйте содержимое seed_bkt_generated.sql и выполните его (RUN).")

if __name__ == "__main__":
    generate_sql()
