# main.py
from fastapi import FastAPI, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import os
import json
from pydantic import ValidationError
from google import genai
from google.genai import types
from dotenv import load_dotenv
from models import Recommendation

# Load environment variables
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Configure Gemini API
client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options=types.HttpOptions(api_version="v1beta")
)

# Initialize FastAPI
app = FastAPI()

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Templates folder
templates = Jinja2Templates(directory="templates")


def parse_gemini_json(advice_text):
    try:
        response_data = json.loads(advice_text)
        if not isinstance(response_data, list) or len(response_data) > 5:
            raise ValueError("Expected an array containing no more than five recommendations")
        return [Recommendation.model_validate(row).model_dump() for row in response_data]
    except (json.JSONDecodeError, ValidationError, ValueError) as exc:
        print("[ERROR] Invalid Gemini response:", type(exc).__name__)
        return []


@app.get("/")
async def index(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"profile": None}
    )


@app.post("/submit")
async def submit(
    request: Request,
    age: int = Form(...),
    gender: str = Form(...),
    known_allergies: str = Form(""),
    current_medications: str = Form(""),
    health_conditions: str = Form(...),
    lifestyle: str = Form(""),
    goals: str = Form("")
):
    profile = {
        "age": age,
        "gender": gender,
        "known_allergies": known_allergies,
        "current_medications": current_medications,
        "health_conditions": health_conditions,
        "lifestyle": lifestyle,
        "goals": goals,
    }
    prompt = f"""
You provide general wellness education, not medical diagnosis or treatment.
Use the submitted profile only to suggest low-risk, general food or habit ideas.
Do not claim to cure, treat, or manage a disease or infection. Do not recommend
starting, stopping, or changing medicines or supplements, and do not invent
clinical certainty, confidence scores, or result timelines. If the concern is a
medical condition, infection, worsening symptom, or medication-related issue,
make clear that a qualified healthcare professional should assess it; do not
offer a substitute treatment plan. Account for listed allergies and medicines,
and avoid suggestions that conflict with them. If a safe suggestion is not
appropriate, return an empty array.

Return only a JSON array of at most five objects with exactly these fields:
- recommendation: a concise general wellness idea
- rationale: a cautious, plain-language explanation
- category: exactly "Food", "Habit", or "Follow-up"
- notes: relevant caveats or clinician follow-up guidance

Submitted profile:
{json.dumps(profile, ensure_ascii=True)}
    """

    try:
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            )
        )
        advice_text = (response.text or "").strip()
        advice_rows = parse_gemini_json(advice_text)
        advice_error = "" if advice_rows else (
            "No suitable wellness suggestions were returned. For condition-specific "
            "or worsening concerns, please contact a healthcare professional."
        )
    except Exception as exc:
        print("[ERROR] Gemini request failed:", type(exc).__name__)
        advice_rows = []
        advice_error = "We could not generate recommendations right now. Please try again."

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "profile": profile,
            "advice": advice_rows,
            "advice_error": advice_error,
        }
    )
