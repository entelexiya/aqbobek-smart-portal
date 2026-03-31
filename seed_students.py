import os
import random
import uuid
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv(dotenv_path="../.env")

SUPABASE_URL = os.getenv("VITE_SUPABASE_URL")
SUPABASE_KEY = os.getenv("VITE_SUPABASE_ANON_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    print("❌ Нет ключей Supabase")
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

def generate_full_sql():
    print("🚀 Генерация учеников + оценок + ачивок...")

    # Получаем список классов из расписания
    try:
        res = supabase.from_("schedule_entries").select("class_code").execute()
        all_classes = sorted(set(row["class_code"] for row in (res.data or []) if row.get("class_code")))
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return

    if not all_classes:
        print("⚠️ В schedule_entries нет классов. Сначала загрузите расписание.")
        return

    print(f"📋 Найдено классов: {len(all_classes)} → {all_classes}")

    STUDENTS_PER_CLASS = 8  # Достаточно для красивого демо

    sql_lines = []
    sql_lines.append("-- Автоматическая генерация учеников для хакатона")
    sql_lines.append("-- Запустите в Supabase SQL Editor")
    sql_lines.append("BEGIN;")
    sql_lines.append("")

    used_names = set()
    all_student_ids = []  # (uuid, class_code, index)

    for class_code in all_classes:
        for i in range(STUDENTS_PER_CLASS):
            # Генерируем уникальное имя
            while True:
                is_male = random.random() < 0.5
                first = random.choice(FIRST_NAMES_MALE if is_male else FIRST_NAMES_FEMALE)
                last = random.choice(LAST_NAMES)
                if not is_male:
                    # Женская фамилия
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
            all_student_ids.append((student_uuid, class_code, len(all_student_ids)))

            # Генерируем email
            email = f"{first.lower()}.{last.lower()}@aqbobek.kz"
            elo = random.randint(800, 1500)

            # СНАЧАЛА создаем пользователя в auth.users, чтобы работал foreign key
            safe_name = full_name.replace("'", "''")
            safe_email = email.replace("'", "''")
            
            sql_lines.append(
                f"INSERT INTO auth.users (id, aud, role, email, encrypted_password, email_confirmed_at, raw_app_meta_data, raw_user_meta_data, created_at, updated_at) "
                f"VALUES ('{student_uuid}', 'authenticated', 'authenticated', '{safe_email}', crypt('password123', gen_salt('bf')), now(), '{{\"provider\":\"email\",\"providers\":[\"email\"]}}', '{{\"full_name\":\"{safe_name}\", \"role\":\"STUDENT\"}}', now(), now());"
            )
            
            # ЗАТЕМ обновляем/создаем profiles (чтобы обойти триггер, делаем ON CONFLICT)
            sql_lines.append(
                f"INSERT INTO public.profiles (id, full_name, role, class_group, total_elo_points) "
                f"VALUES ('{student_uuid}', '{safe_name}', 'STUDENT', '{class_code}', {elo}) "
                f"ON CONFLICT (id) DO UPDATE SET class_group = '{class_code}', full_name = '{safe_name}', total_elo_points = {elo};"
            )

    sql_lines.append("")
    sql_lines.append("-- Оценки для каждого ученика")

    for student_uuid, class_code, idx in all_student_ids:
        for subj in SUBJECTS:
            # Делаем интересные паттерны
            if idx % 5 == 0 and subj == "Физика":
                pattern = "Crisis"
            elif idx % 7 == 0 and subj == "Математика":
                pattern = "Struggling"
            elif idx % 3 == 0:
                pattern = "Excellent"
            else:
                pattern = random.choice(["Good", "Good", "Excellent", "Struggling"])

            scores = SCORE_PATTERNS[pattern]
            topics = TOPICS[subj]

            for i, score in enumerate(scores):
                noise = random.randint(-5, 5) if score > 50 else random.randint(-2, 2)
                final_score = max(0, min(100, score + noise))
                topic = topics[i % len(topics)].replace("'", "''")

                sql_lines.append(
                    f"INSERT INTO public.grades (student_id, subject, score, topic) "
                    f"VALUES ('{student_uuid}', '{subj}', {final_score}, '{topic}');"
                )

    sql_lines.append("")
    sql_lines.append("-- Достижения")

    for student_uuid, class_code, idx in all_student_ids:
        # Даём 1-2 ачивки случайно
        num_achievements = random.randint(0, 2)
        chosen = random.sample(ACHIEVEMENTS, min(num_achievements, len(ACHIEVEMENTS)))
        for title, icon in chosen:
            sql_lines.append(
                f"INSERT INTO public.achievements (student_id, title, icon) "
                f"VALUES ('{student_uuid}', '{title}', '{icon}');"
            )

    sql_lines.append("")
    sql_lines.append("COMMIT;")

    output_path = "../seed_students_full.sql"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(sql_lines))

    total_students = len(all_student_ids)
    total_grades = total_students * len(SUBJECTS) * 6
    print(f"✅ Готово! Файл: seed_students_full.sql")
    print(f"   👨‍🎓 Учеников: {total_students} (по {STUDENTS_PER_CLASS} на класс)")
    print(f"   📝 Оценок: ~{total_grades}")
    print(f"   🏆 Ачивок: случайные")
    print(f"")
    print(f"➡️ Скопируйте содержимое seed_students_full.sql в Supabase SQL Editor и нажмите RUN!")

if __name__ == "__main__":
    generate_full_sql()
