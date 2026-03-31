import os
import random
import uuid
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv(dotenv_path="../.env")

SUPABASE_URL = os.getenv("VITE_SUPABASE_URL")
# ВАЖНО: Для обхода RLS (Row Level Security) при массовой вставке
# нужно использовать SERVICE_ROLE ключ, а не ANON ключ!
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("VITE_SUPABASE_SERVICE_ROLE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    print("❌ Нет ключа Service Role (или URL).")
    print("Пожалуйста, добавьте SUPABASE_SERVICE_ROLE_KEY в ваш файл .env")
    print("Service Role Key можно найти в Supabase: Project Settings -> API -> service_role secret")
    exit(1)

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Реалистичные казахские имена
FIRST_NAMES_MALE = [
    "Алихан", "Нурсултан", "Ерасыл", "Арман", "Диас", "Тимур", "Елдос", "Бекзат",
    "Дамир", "Санжар", "Адиль", "Ернар", "Мирас", "Ильяс", "Асет", "Нурали",
    "Ринат", "Руслан", "Данияр", "Жандос", "Кайрат", "Максат", "Султан", "Аян",
    "Темирлан", "Берик", "Нуржан", "Сакен", "Олжас", "Абай"
]
FIRST_NAMES_FEMALE = [
    "Айгерим", "Дильназ", "Камила", "Аяулым", "Назерке", "Мадина", "Алия", "Томирис",
    "Жанель", "Аружан", "Дана", "Инжу", "Малика", "Сабина", "Амина", "Нурай",
    "Акбота", "Жансая", "Айсулу", "Меруерт", "Динара", "Балжан", "Гульнар", "Аида",
    "Карина", "Самал", "Зарина", "Дарига", "Лаура", "Асылай"
]
LAST_NAMES = [
    "Ахметов", "Нурланов", "Жумабеков", "Сериков", "Касымов", "Оразбеков", "Тулегенов",
    "Байжанов", "Мусаев", "Алимов", "Кенжебаев", "Ермеков", "Сатыбалдиев", "Абдраимов",
    "Бекбосынов", "Токтаров", "Куанышев", "Абишев", "Рахимов", "Турсынбаев",
    "Жунусов", "Мукашев", "Сыдыков", "Калиев", "Досмухамедов", "Баймуратов",
    "Исмаилов", "Кулбаев", "Нуркенов", "Тажибаев"
]

SUBJECTS = ["Математика", "Физика", "Информатика", "История"]

SCORE_PATTERNS = {
    "Excellent": [95, 92, 98, 100, 95, 96],
    "Good":      [85, 88, 82, 90, 85, 87],
    "Struggling": [65, 60, 70, 75, 72, 80],
    "Crisis":    [85, 75, 60, 50, 40, 35],
}

TOPICS = {
    "Математика": ["Дроби", "Уравнения", "Функции", "Алгебра", "Геометрия", "Тригонометрия"],
    "Физика": ["Кинематика", "Динамика", "Оптика", "Термодинамика", "Электричество", "Магнетизм"],
    "Информатика": ["Основы ПК", "Алгоритмы", "Python", "Циклы", "Массивы", "ООП"],
    "История": ["Древний мир", "Средние века", "Новое время", "XX век", "История РК", "Современность"],
}

ACHIEVEMENTS = [
    ("Math Genius", "🧠"), ("Code Ninja", "🥷"), ("Hackathon Winner", "🏆"),
    ("Science Star", "⭐"), ("History Buff", "📚"), ("Олимпиадник", "🏅"),
    ("Best Project", "🎯"), ("Team Leader", "👑"),
]

def generate_and_push_directly():
    print("🚀 Генерация учеников + оценок + ачивок (Прямая вставка в Supabase!)...")

    # Получаем список классов из расписания
    try:
        res = supabase.from_("schedule_entries").select("class_code").execute()
        all_classes = sorted(set(row["class_code"] for row in (res.data or []) if row.get("class_code")))
    except Exception as e:
        print(f"❌ Ошибка получения классов: {e}")
        return

    if not all_classes:
        print("⚠️ В schedule_entries нет классов. Сначала загрузите расписание.")
        return

    print(f"📋 Найдено классов: {len(all_classes)} → {all_classes}")

    STUDENTS_PER_CLASS = 8 
    used_names = set()
    
    profiles_to_insert = []
    grades_to_insert = []
    achievements_to_insert = []

    print("🧩 Генерируем данные...")
    for class_code in all_classes:
        for i in range(STUDENTS_PER_CLASS):
            while True:
                is_male = random.random() < 0.5
                first = random.choice(FIRST_NAMES_MALE if is_male else FIRST_NAMES_FEMALE)
                last = random.choice(LAST_NAMES)
                if not is_male:
                    if last.endswith("ов"):
                        last = last[:-2] + "ова"
                    elif last.endswith("ев"):
                        last = last[:-2] + "ева"
                    elif last.endswith("ин"):
                        last = last + "а"
                full_name = f"{last} {first}"
                if full_name not in used_names:
                    used_names.add(full_name)
                    break

            student_uuid = str(uuid.uuid4())
            elo = random.randint(800, 1500)

            profiles_to_insert.append({
                "id": student_uuid,
                "full_name": full_name,
                "role": "STUDENT",
                "class_group": class_code,
                "total_elo_points": elo
            })

            # Генерируем оценки
            for subj in SUBJECTS:
                if len(profiles_to_insert) % 5 == 0 and subj == "Физика":
                    pattern = "Crisis"
                elif len(profiles_to_insert) % 7 == 0 and subj == "Математика":
                    pattern = "Struggling"
                elif len(profiles_to_insert) % 3 == 0:
                    pattern = "Excellent"
                else:
                    pattern = random.choice(["Good", "Good", "Excellent", "Struggling"])

                scores = SCORE_PATTERNS[pattern]
                topics = TOPICS[subj]

                for i, score in enumerate(scores):
                    noise = random.randint(-5, 5) if score > 50 else random.randint(-2, 2)
                    final_score = max(0, min(100, score + noise))
                    topic = topics[i % len(topics)]

                    grades_to_insert.append({
                        "student_id": student_uuid,
                        "subject": subj,
                        "score": final_score,
                        "topic": topic
                    })

            # Генерируем достижения
            num_achievements = random.randint(0, 2)
            chosen = random.sample(ACHIEVEMENTS, min(num_achievements, len(ACHIEVEMENTS)))
            for title, icon in chosen:
                achievements_to_insert.append({
                    "student_id": student_uuid,
                    "title": title,
                    "icon": icon
                })
                
    # Batch Insert helper
    def batch_insert(table_name, data_list, batch_size=500):
        total = len(data_list)
        inserted = 0
        for i in range(0, total, batch_size):
            batch = data_list[i:i + batch_size]
            try:
                # supabase python client insert natively supports sending multiple rows as list of dicts
                supabase.table(table_name).upsert(batch).execute()
                inserted += len(batch)
                print(f"   [+] Выгружено {inserted}/{total} в {table_name}")
            except Exception as e:
                print(f"❌ Ошибка выгрузки в {table_name}: {e}")

    print("🚀 Выгружаем профили (profiles)...")
    batch_insert("profiles", profiles_to_insert)
    
    print("🚀 Выгружаем оценки (grades)...")
    batch_insert("grades", grades_to_insert, batch_size=2000)
    
    print("🚀 Выгружаем достижения (achievements)...")
    batch_insert("achievements", achievements_to_insert)

    print(f"\n✅ Готово! Все ученики, оценки и достижения загружены в Supabase!")

if __name__ == "__main__":
    generate_and_push_directly()
