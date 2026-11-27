# HarmonyHealthAI

HarmonyHealthAI is a small FastAPI web app that collects a user's health context and asks Google's Gemini API for general wellness ideas. It displays the submitted concern and goal above the response and validates the returned JSON before rendering it.

## Requirements

- Python 3.13 or a compatible modern Python version
- A Google Gemini API key

## Run locally

From the project directory, create and activate a virtual environment, then install the dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Create a `.env` file in the project root and add your API key:

```text
GEMINI_API_KEY=your_api_key
```

Start the development server:

```bash
uvicorn main:app --reload
```

Open <http://127.0.0.1:8000> in your browser.

## Current behavior

- The form accepts age, gender, allergies, medications, health conditions, lifestyle, and goals.
- The app sends this information to the Gemini API using the `gemini-3.6-flash` model and requests JSON output through the `v1beta` API.
- Pydantic validates recommendation fields before the results are shown.
- Submitted values are retained in the form and displayed with the results.
- The app does not currently save patient profiles, consultations, or recommendation history. `database.py` defines a SQLAlchemy model, but it is not connected to the web request flow.

## Privacy and medical-use notice

Submitted health information is sent to Google's Gemini API to generate a response. Do not enter identifying or sensitive patient information into this prototype. The app has no user authentication, access controls, or medical-record security features.

Responses are generated for general wellness education only. They are not a diagnosis, treatment plan, or substitute for a qualified healthcare professional. Model output can be inaccurate; have medical concerns reviewed by a clinician.

Keep `.env` private. It is listed in `.gitignore`; never commit API keys.