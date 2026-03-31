import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from supabase import create_client, Client

# Загружаем ключи из .env файла в корне проекта
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

# --- 1. SETUP ---
api_key = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

SUPABASE_URL = os.getenv("VITE_SUPABASE_URL")
SUPABASE_KEY = os.getenv("VITE_SUPABASE_ANON_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Missing Supabase credentials in .env")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# --- 2. THE PEDAGOGICAL GROUND TRUTH (Documents to Embed) ---
# In a real 100/100 scenario, this might come from PDF scraping, but here we embed a robust base matrix.
DOCUMENTS = [
    {
        "subject": "Физика",
        "content": "Для учеников с BKT < 0.5 (дефицит понимания): Рекомендуйте кинематическое моделирование через визуальные симуляторы (PhET). Начинать с качественных задач без формул, чтобы закрепить концепт силы. Ключевая метрика — понимание векторов."
    },
    {
        "subject": "Физика",
        "content": "Для учеников с BKT > 0.8: Избегайте базового зазубривания формул. Переводите профиль на открытые задачи (Олимпиадный уровень). Практика: вывод законов сохранения энергии из уравнений Ньютона."
    },
    {
        "subject": "Математика",
        "content": "Дефицит в алгебре (BKT < 0.5): Часто связан со слабым пониманием абстракций (переменных). Метод интервенции: 'Scaffolding'. Разбивать сложные алгебраические дроби на изолированные арифметические шаги."
    },
    {
        "subject": "Математика",
        "content": "Спад успеваемости по геометрии: Если P(S) (Slip) высокий, проблема не в концепте, а во внимании. Использовать метод 'Peer Teaching' (обмен ролями ученик-учитель). Доказательство теорем вслух."
    },
    {
        "subject": "Информатика",
        "content": "Проблема с синтаксической логикой: Если код не компилируется, не давать готовых ответов. Только Rubber Duck Debugging. Объяснение построчного выполнения (Трассировка)."
    },
    {
        "subject": "История",
        "content": "Критическое падение баллов: Частая проблема — это заучивание дат без понимания каузальности. Вектор вмешательства: Построение причинно-следственных графов событий. Использовать дебаты для закрепления."
    }
]

def embed_text(text: str) -> list[float]:
    """Генерирует 768-мерный вектор через Gemini"""
    result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=768)
    )
    return result.embeddings[0].values

def seed_database():
    print("Начинаем генерацию RAG Embeddings...")
    
    # Сначала очистим старые документы
    supabase.table("pedagogical_documents").delete().neq("content", "impossible_string_to_clear_all").execute()

    for doc in DOCUMENTS:
        print(f"Веторизуем: [{doc['subject']}] {doc['content'][:50]}...")
        vector = embed_text(doc["content"])
        
        # Инсертим в Supabase (Postgres автоматически скастит JSON массив в тип vector)
        response = supabase.table("pedagogical_documents").insert({
            "subject": doc["subject"],
            "content": doc["content"],
            "embedding": vector
        }).execute()
        
        if len(response.data) > 0:
            print(" -> OK")
        else:
            print(" -> ОШИБКА INSERT")

    print("\n✅ RAG База данных успешно заполнена и готова к COSINE SIMILARITY поиску!")

if __name__ == "__main__":
    seed_database()
