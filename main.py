# main.py
import asyncio
import json
import logging
import os
from typing import Literal

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from google import genai
from google.genai import errors, types
from dotenv import load_dotenv
from models import Recommendation
from starlette.concurrency import run_in_threadpool

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-3.5-flash-lite"
MAX_GEMINI_ATTEMPTS = 3
logger = logging.getLogger(__name__)

client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options=types.HttpOptions(api_version="v1beta")
)

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


def parse_gemini_json(advice_text):
    try:
        response_data = json.loads(advice_text)
        if not isinstance(response_data, list) or len(response_data) > 5:
            raise ValueError("Expected an array containing no more than five recommendations")
        return [Recommendation.model_validate(row).model_dump() for row in response_data]
    except (json.JSONDecodeError, ValidationError, ValueError) as exc:
        logger.warning("Invalid Gemini response: %s", type(exc).__name__)
        return []


async def generate_recommendations(prompt: str):
    for attempt in range(MAX_GEMINI_ATTEMPTS):
        try:
            return await run_in_threadpool(
                client.models.generate_content,
                model=GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json"
                )
            )
        except errors.APIError as exc:
            retryable = exc.code == 429 or 500 <= exc.code < 600
            if not retryable or attempt == MAX_GEMINI_ATTEMPTS - 1:
                raise

            delay = 0.5 * (2 ** attempt)
            logger.warning(
                "Gemini returned HTTP %s (%s); retrying in %.1f seconds "
                "(attempt %s/%s)",
                exc.code,
                exc.status,
                delay,
                attempt + 1,
                MAX_GEMINI_ATTEMPTS,
            )
            await asyncio.sleep(delay)

    raise RuntimeError("Gemini request attempts exhausted without a response")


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
    age: int = Form(..., ge=1, le=120),
    gender: Literal[
        "Female",
        "Male",
        "Non-binary",
        "Another identity",
        "Prefer not to say",
    ] = Form("Prefer not to say"),
    country: str = Form("", max_length=100),
    known_allergies: str = Form("", max_length=500),
    current_medications: str = Form("", max_length=1000),
    health_conditions: str = Form(..., max_length=1000),
    lifestyle: str = Form("", max_length=500),
    goals: str = Form("", max_length=500),
    consent: Literal["accepted"] = Form(...),
):
    if consent != "accepted":
        raise HTTPException(
            status_code=400,
            detail="Consent is required before sending profile details to Gemini.",
        )

    profile = {
        "age": age,
        "gender": gender,
        "country": country,
        "known_allergies": known_allergies,
        "current_medications": current_medications,
        "health_conditions": health_conditions,
        "lifestyle": lifestyle,
        "goals": goals,
    }
    prompt = f"""
You provide general wellness education, not medical diagnosis or treatment.
Use the submitted profile only to suggest low-risk, general food or habit ideas.
When a country is provided, consider commonly available ingredients and local
food context without assuming the user's personal diet or culture. If no country
is provided, keep food ideas broadly applicable.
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
        response = await generate_recommendations(prompt)
        advice_text = (response.text or "").strip()
        advice_rows = parse_gemini_json(advice_text)
        advice_error = "" if advice_rows else (
            "No suitable wellness suggestions were returned. For condition-specific "
            "or worsening concerns, please contact a healthcare professional."
        )
    except errors.APIError as exc:
        logger.error(
            "Gemini API request failed (HTTP %s, %s): %s",
            exc.code,
            exc.status,
            exc.message,
        )
        advice_rows = []
        if exc.code == 429:
            advice_error = (
                "The recommendation service is rate-limited right now. "
                "Please wait a minute and try again."
            )
        elif 500 <= exc.code < 600:
            advice_error = (
                "The recommendation service is temporarily unavailable. "
                "Please try again in a few minutes."
            )
        else:
            advice_error = (
                "We could not generate recommendations. Please try again later "
                "or check the server configuration."
            )
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "profile": profile,
            "advice": advice_rows,
            "advice_error": advice_error,
        }
    )
