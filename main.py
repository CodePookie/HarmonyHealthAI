# main.py
from fastapi import FastAPI, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import os
import json
import google.generativeai as genai
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Configure Gemini API
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel(model_name="gemini-2.5-flash")

# Initialize FastAPI
app = FastAPI()

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Templates folder
templates = Jinja2Templates(directory="templates")


def parse_gemini_json(advice_text):
    """
    Parse JSON response from Gemini into a list of dictionaries.
    """
    try:
        advice_rows = json.loads(advice_text)
        print("[DEBUG] Parsed JSON successfully:", advice_rows)
        return advice_rows
    except json.JSONDecodeError as e:
        print("[ERROR] Failed to parse JSON from Gemini:", e)
        print("[DEBUG] Raw Gemini response:", advice_text)
        return []


@app.get("/")
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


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
    # Build user profile string
    user_profile = f"""
    Age: {age}
    Gender: {gender}
    Known Allergies: {known_allergies}
    Current Medications: {current_medications}
    Health Conditions: {health_conditions}
    Lifestyle: {lifestyle}
    Goals: {goals}
    """
    print("[DEBUG] User Profile:\n", user_profile)

    # Build Gemini prompt requesting JSON output
    prompt = f"""
        System Prompt:
        You are a personalized medical lifestyle assistant.
        Based on the following user profile, generate a JSON array of recommendations.
        Each recommendation should have these fields:
        - recommendation (Food or Habit)
        - health_benefit (Description of benefit)
        - internal_system (Internal system supported)
        - expected_results (Visible results timeline)
        - confidence_score (Numeric 0-100)
        - notes (Any additional guidance or caution)
        User Profile:
        {user_profile}
        
        Output **ONLY valid JSON**, sorted by confidence_score descending, and **limit to top 5 items**.
        Do not include any extra text.
    """
    print("[DEBUG] Prompt sent to Gemini:\n", prompt)

    # Call Gemini API
    response = model.generate_content(prompt)

    print("[DEBUG] Raw Gemini response text:\n", response)
    # Extract text from Gemini response safely
    advice_text = ""
    if response.candidates:
        candidate = response.candidates[0]
        content = candidate.content
        if hasattr(content, "parts"):
            advice_text = "".join([part.text for part in content.parts if hasattr(part, "text")])
        elif hasattr(content, "text"):
            advice_text = content.text

    print("[DEBUG] Raw Gemini response text:\n", advice_text)
    advice_text = advice_text.strip().strip("```json").strip("```").strip()

    # Parse JSON into rows
    # advice_rows = parse_gemini_json(advice_text)

    # Parse JSON
    try:
        advice_rows = json.loads(advice_text)
        print("[DEBUG] Parsed JSON rows:\n", advice_rows)
    except json.JSONDecodeError as e:
        print("[ERROR] Failed to parse JSON:", e)
        advice_rows = []

    # Return template response
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "advice": advice_rows}
    )
