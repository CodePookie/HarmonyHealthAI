import json
import os
import unittest
from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient
from google.genai import errors

with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
    import main


def valid_form_data():
    return {
        "age": "30",
        "gender": "Prefer not to say",
        "health_conditions": "General wellbeing",
        "consent": "accepted",
    }


class RecommendationParsingTests(unittest.TestCase):
    def test_parses_valid_recommendations(self):
        response = (
            '[{"recommendation":"Take a short walk","rationale":"It may support '
            'general wellbeing.","category":"Habit","notes":""}]'
        )

        result = main.parse_gemini_json(response)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["category"], "Habit")

    def test_rejects_more_than_five_recommendations(self):
        row = {
            "recommendation": "A general idea",
            "rationale": "A cautious rationale",
            "category": "Habit",
            "notes": "",
        }

        result = main.parse_gemini_json(json.dumps([row] * 6))

        self.assertEqual(result, [])


class RecommendationRetryTests(unittest.IsolatedAsyncioTestCase):
    async def test_retries_a_temporary_server_error(self):
        temporary_error = errors.ServerError(
            503, {"status": "UNAVAILABLE", "message": "Temporary failure"}
        )
        expected_response = Mock(text="[]")

        with (
            patch.object(
                main.client.models,
                "generate_content",
                side_effect=[temporary_error, expected_response],
            ) as generate,
            patch("main.asyncio.sleep", new_callable=AsyncMock) as sleep,
        ):
            result = await main.generate_recommendations("test prompt")

        self.assertIs(result, expected_response)
        self.assertEqual(generate.call_count, 2)
        sleep.assert_awaited_once_with(0.5)

    async def test_retries_a_rate_limit_error(self):
        rate_limit_error = errors.ClientError(
            429, {"status": "RESOURCE_EXHAUSTED", "message": "Rate limited"}
        )
        expected_response = Mock(text="[]")

        with (
            patch.object(
                main.client.models,
                "generate_content",
                side_effect=[rate_limit_error, expected_response],
            ) as generate,
            patch("main.asyncio.sleep", new_callable=AsyncMock) as sleep,
        ):
            result = await main.generate_recommendations("test prompt")

        self.assertIs(result, expected_response)
        self.assertEqual(generate.call_count, 2)
        sleep.assert_awaited_once_with(0.5)

    async def test_does_not_retry_non_rate_limit_client_error(self):
        client_error = errors.ClientError(
            400, {"status": "INVALID_ARGUMENT", "message": "Bad request"}
        )

        with patch.object(
            main.client.models,
            "generate_content",
            side_effect=client_error,
        ) as generate:
            with self.assertRaises(errors.ClientError):
                await main.generate_recommendations("test prompt")

        generate.assert_called_once()


class FormValidationTests(unittest.TestCase):
    def test_homepage_shows_privacy_notice_and_consent(self):
        response = TestClient(main.app).get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn('name="country"', response.text)
        self.assertIn("sent to Google Gemini", response.text)
        self.assertIn('name="consent"', response.text)

    def test_rejects_age_outside_allowed_range_before_calling_gemini(self):
        form_data = {
            "age": "121",
            "gender": "Prefer not to say",
            "health_conditions": "General wellbeing",
            "consent": "accepted",
        }

        with patch.object(main.client.models, "generate_content") as generate:
            response = TestClient(main.app).post("/submit", data=form_data)

        self.assertEqual(response.status_code, 422)
        generate.assert_not_called()

    def test_valid_submission_renders_mocked_recommendation(self):
        form_data = valid_form_data()
        form_data["country"] = "India"
        response_body = (
            '[{"recommendation":"Take a short walk","rationale":"It may support '
            'general wellbeing.","category":"Habit","notes":""}]'
        )

        with patch.object(
            main.client.models,
            "generate_content",
            return_value=Mock(text=response_body),
        ) as generate:
            response = TestClient(main.app).post(
                "/submit", data=form_data
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Take a short walk", response.text)
        self.assertIn("Country/region: India", response.text)
        self.assertEqual(generate.call_args.kwargs["model"], main.GEMINI_MODEL)
        self.assertIn("India", generate.call_args.kwargs["contents"])

    def test_server_error_shows_temporary_outage_message(self):
        error = errors.ServerError(
            503, {"status": "UNAVAILABLE", "message": "Temporary failure"}
        )

        with patch("main.generate_recommendations", side_effect=error):
            response = TestClient(main.app).post(
                "/submit", data=valid_form_data()
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("temporarily unavailable", response.text)

    def test_rate_limit_shows_wait_and_retry_message(self):
        error = errors.ClientError(
            429, {"status": "RESOURCE_EXHAUSTED", "message": "Rate limited"}
        )

        with patch("main.generate_recommendations", side_effect=error):
            response = TestClient(main.app).post(
                "/submit", data=valid_form_data()
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("rate-limited", response.text)

    def test_requires_privacy_consent(self):
        form_data = {
            "age": "30",
            "gender": "Prefer not to say",
            "health_conditions": "General wellbeing",
        }

        response = TestClient(main.app).post("/submit", data=form_data)

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
