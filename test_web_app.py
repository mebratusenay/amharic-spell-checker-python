import unittest

from app import MAX_TEXT_LENGTH, create_app


class WebAppTests(unittest.TestCase):
    def setUp(self):
        app = create_app(dictionary={"ሰላም"}, load_default_model=False)
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_homepage_loads(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Amharic Spell Checker", response.data)

    def test_check_underlines_unknown_word_and_preserves_input(self):
        text = "ሰላሚ, ሰላም!\n"
        response = self.client.post("/api/check", json={"text": text})

        self.assertEqual(response.status_code, 200)
        segments = response.json["segments"]
        self.assertEqual("".join(segment["text"] for segment in segments), text)
        marked = [segment for segment in segments if "suggestions" in segment]
        self.assertEqual(marked, [{"text": "ሰላሚ", "suggestions": ["ሰላም"]}])

    def test_invalid_payload_returns_json_error(self):
        response = self.client.post("/api/check", json={"text": 42})

        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json)

    def test_text_over_limit_is_rejected(self):
        response = self.client.post(
            "/api/check", json={"text": "ሰ" * (MAX_TEXT_LENGTH + 1)}
        )

        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
