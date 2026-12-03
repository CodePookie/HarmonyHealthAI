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

## Run tests

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

## Current behavior

- The form validates age and input lengths, requires acknowledgement before sending information to Google Gemini, and displays a loading state while generating ideas.
- An optional country/region field helps contextualize food suggestions using local ingredient availability without assuming individual preferences.
- The app sends this information to the Gemini API using the `gemini-3.5-flash-lite` model and requests JSON output through the `v1beta` API.
- Temporary Gemini rate limits and server errors are retried up to two times with a short backoff.
- Pydantic validates recommendation fields before the results are shown.
- Submitted values are retained in the form and displayed with the results.
- The app does not currently save patient profiles, consultations, or recommendation history. `database.py` defines a SQLAlchemy model, but it is not connected to the web request flow.

## Privacy and medical-use notice

Submitted health information is sent to Google's Gemini API to generate a response. Do not enter identifying or sensitive patient information into this prototype. The app has no user authentication, access controls, or medical-record security features.

Responses are generated for general wellness education only. They are not a diagnosis, treatment plan, or substitute for a qualified healthcare professional. Model output can be inaccurate; have medical concerns reviewed by a clinician.

Keep `.env` private. It is listed in `.gitignore`; never commit API keys.