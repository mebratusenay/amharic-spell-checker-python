from __future__ import annotations

from pathlib import Path

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from language_model import NGramLanguageModel, WORD_PATTERN
from spellcheck import (
    DEFAULT_REAL_WORD_MARGIN,
    DEFAULT_WORD_LIST,
    check_tokens,
    load_dictionary,
)


ROOT = Path(__file__).parent
DEFAULT_MODEL = ROOT / "models" / "amharic_trigram.json.gz"
MAX_TEXT_LENGTH = 10_000


def _annotate_text(
    text: str,
    dictionary: set[str],
    language_model: NGramLanguageModel | None,
) -> list[dict]:
    segments: list[dict] = []

    def add_plain_text(value: str) -> None:
        if not value:
            return
        if segments and "suggestions" not in segments[-1]:
            segments[-1]["text"] += value
        else:
            segments.append({"text": value})

    for line in text.splitlines(keepends=True):
        matches = list(WORD_PATTERN.finditer(line))
        findings = {
            index: suggestions
            for index, _, suggestions in check_tokens(
                [match.group() for match in matches],
                dictionary,
                language_model,
                DEFAULT_REAL_WORD_MARGIN,
            )
        }
        cursor = 0
        for index, match in enumerate(matches):
            add_plain_text(line[cursor : match.start()])
            word = match.group()
            if index in findings:
                segments.append(
                    {"text": word, "suggestions": findings[index]}
                )
            else:
                add_plain_text(word)
            cursor = match.end()
        add_plain_text(line[cursor:])

    return segments


def create_app(
    dictionary: set[str] | None = None,
    language_model: NGramLanguageModel | None = None,
    *,
    load_default_model: bool = True,
) -> Flask:
    if dictionary is None:
        dictionary = load_dictionary(DEFAULT_WORD_LIST)
    if language_model is None and load_default_model:
        language_model = NGramLanguageModel.load(DEFAULT_MODEL)

    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 128 * 1024

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.post("/api/check")
    def check():
        if not request.is_json:
            return jsonify(error="Send the text as JSON."), 415
        try:
            payload = request.get_json()
        except BadRequest:
            return jsonify(error="The request body must be valid JSON."), 400
        if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
            return jsonify(error='JSON must contain a string field named "text".'), 400
        text = payload["text"]
        if len(text) > MAX_TEXT_LENGTH:
            return jsonify(
                error=f"Text must be {MAX_TEXT_LENGTH} characters or fewer."
            ), 413
        return jsonify(segments=_annotate_text(text, dictionary, language_model))

    @app.errorhandler(RequestEntityTooLarge)
    def request_too_large(_error):
        return jsonify(error="Request body is too large."), 413

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
