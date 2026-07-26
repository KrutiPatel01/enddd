from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from groq import Groq
import mysql.connector
import os

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",  # Replace with your real MySQL password
        database="foodchows"
    )


# =========================================================
# FETCH ITEMS FROM DATABASE
# =========================================================

def fetch_items_from_db():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM food_items")

    items = cursor.fetchall()

    cursor.close()
    conn.close()

    return items


# =========================================================
# CREATE TRANSLATION TABLE
# =========================================================

def ensure_translations_table(cursor):

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS item_translations (

            id INT AUTO_INCREMENT PRIMARY KEY,

            item_name VARCHAR(255) NOT NULL,

            language VARCHAR(50) NOT NULL,

            translated_name TEXT NOT NULL,

            updated_at TIMESTAMP
            DEFAULT CURRENT_TIMESTAMP
            ON UPDATE CURRENT_TIMESTAMP,

            UNIQUE KEY unique_item_lang
            (item_name, language)

        )
    """)


# =========================================================
# TRANSLATION FUNCTION
# =========================================================

def translate_item_core(
    text: str,
    target_language: str,
    content_type: str
):

    prompt = f"""
You are a professional translator specializing in restaurant menus,
food delivery applications, and culinary content.

Translate the following English food content into {target_language}.

CONTENT TYPE:
{content_type}

ENGLISH TEXT:
{text}

IMPORTANT TRANSLATION RULES:

1. Translate the meaning naturally, not word-for-word.

2. Make the translation sound natural to a native speaker
   of {target_language}.

3. Preserve the original meaning and all important food details.

4. Use natural language that people commonly understand.

5. Avoid awkward literal translations.

6. Do not add information that is not present in the original text.

7. Do not remove important information from the original text.

8. For restaurant descriptions:
   - Use elegant and appetizing restaurant-menu language.
   - Preserve the original food-related meaning.
   - Make the sentence flow naturally.
   - Do not translate cooking or food expressions word-by-word.

9. For ingredients:
   - Translate each ingredient accurately.
   - Keep the ingredients in the same order.
   - Do not add extra ingredients.
   - Do not remove ingredients.

10. Common food names such as pizza, pasta, spaghetti,
    burger, momo, chocolate, ice cream, etc. may remain
    in commonly understood forms when that sounds more natural.

11. Return ONLY the translated text.

12. Do not include:
    - Explanations
    - Notes
    - English text
    - Markdown
    - Quotes around the answer

Translate the text naturally and meaningfully.
"""

    completion = client.chat.completions.create(

        model="llama-3.3-70b-versatile",

        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],

        max_tokens=800

    )

    translated_text = (
        completion
        .choices[0]
        .message
        .content
        .strip()
    )

    return {

        "original": text,

        "language": target_language,

        "translated": translated_text

    }


# =========================================================
# HOME API
# =========================================================

@app.get("/")
def home_api_fallback():

    return {
        "message":
        "FoodChow Translation Feature is running"
    }


# =========================================================
# GET ALL ITEMS
# =========================================================

@app.get("/items")
def get_items():

    return fetch_items_from_db()


# =========================================================
# TRANSLATION REQUEST MODEL
# =========================================================

class TranslateRequest(BaseModel):

    item_name: str

    target_languages: list[str]

    content_type: str = "restaurant_menu_description"


# =========================================================
# TRANSLATE CONTENT
# =========================================================

@app.post("/translate")
def translate_item(request: TranslateRequest):

    results = {}

    for language in request.target_languages:

        results[language] = translate_item_core(

            text=request.item_name,

            target_language=language,

            content_type=request.content_type

        )

    return {

        "item_name": request.item_name,

        "content_type": request.content_type,

        "translations": results

    }


# =========================================================
# SAVE TRANSLATIONS REQUEST MODEL
# =========================================================

class SaveAllRequest(BaseModel):

    item_name: str

    translations: dict[str, str]


# =========================================================
# SAVE ALL TRANSLATIONS
# =========================================================

@app.post("/save-all")
def save_all(request: SaveAllRequest):

    conn = get_db_connection()

    cursor = conn.cursor()

    ensure_translations_table(cursor)

    for language, translated_name in request.translations.items():

        cursor.execute(

            """
            INSERT INTO item_translations
            (
                item_name,
                language,
                translated_name
            )

            VALUES (%s, %s, %s)

            ON DUPLICATE KEY UPDATE

            translated_name = VALUES(translated_name)
            """,

            (

                request.item_name,

                language,

                translated_name

            )

        )

    conn.commit()

    cursor.close()

    conn.close()

    return {

        "success": True,

        "message":
        "All translations saved successfully."

    }