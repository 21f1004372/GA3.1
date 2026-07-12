import base64
import json
import os
import re

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from google.genai import types

app = FastAPI()

# CORS: allow the grader's Cloudflare Worker (or anyone) to call this endpoint.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

MODEL = "gemini-2.5-flash"  # fast, cheap, vision-capable model


class AnswerImageRequest(BaseModel):
    image_base64: str
    question: str


class AnswerImageResponse(BaseModel):
    answer: str


def detect_media_type(b64: str) -> str:
    """Sniff the image type from the base64 payload's magic bytes."""
    try:
        header = base64.b64decode(b64[:40] + "==", validate=False)
    except Exception:
        return "image/png"
    if header.startswith(b"\x89PNG"):
        return "image/png"
    if header.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if header[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if header.startswith(b"RIFF") and b"WEBP" in header:
        return "image/webp"
    return "image/png"


def strip_data_url_prefix(b64: str) -> str:
    """Handle inputs that include a data: URL prefix instead of raw base64."""
    if b64.startswith("data:") and ";base64," in b64:
        return b64.split(";base64,", 1)[1]
    return b64


def clean_numeric_answer(text: str) -> str:
    """
    If the model's answer looks like it's meant to be numeric but has
    stray currency symbols, commas, or units, strip them down to a bare number.
    Otherwise return the text unchanged.
    """
    stripped = text.strip()

    # If it's already a clean bare number, keep it.
    if re.fullmatch(r"-?\d+(\.\d+)?", stripped):
        return stripped

    # Try to extract a numeric value if the text is "numeric-ish"
    # (e.g. "$4,089.35", "4089.35 USD", "4,089").
    match = re.search(r"-?\d[\d,]*(\.\d+)?", stripped)
    if match and re.search(r"[\d]", stripped):
        # Only apply this cleanup if the rest of the string looks like
        # currency/units clutter rather than genuine words/answer text.
        remainder = stripped.replace(match.group(0), "").strip()
        if len(remainder) <= 5 and re.fullmatch(r"[\$€£¥,%\sA-Za-z\.]*", remainder):
            return match.group(0).replace(",", "")

    return stripped


@app.get("/")
def health():
    return {"status": "ok"}


@app.post("/answer-image", response_model=AnswerImageResponse)
def answer_image(req: AnswerImageRequest):
    if not req.image_base64 or not req.question:
        raise HTTPException(status_code=400, detail="image_base64 and question are required")

    b64 = strip_data_url_prefix(req.image_base64)
    media_type = detect_media_type(b64)

    system_prompt = (
        "You are a precise document/chart/table reading assistant. "
        "You will be shown an image (receipt, invoice, data table, chart, etc.) "
        "and asked a question about it. "
        "Respond with ONLY the raw answer value - no explanation, no labels, "
        "no currency symbols, no units, no extra words. "
        "If the answer is numeric, return just the number (e.g. 4089.35). "
        "If it is text, return just the text value."
    )

    try:
        image_bytes = base64.b64decode(b64)
        response = client.models.generate_content(
            model=MODEL,
            contents=[
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_bytes(data=image_bytes, mime_type=media_type),
                        types.Part.from_text(text=req.question),
                    ],
                )
            ],
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                max_output_tokens=256,
                temperature=0,
            ),
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Model call failed: {e}")

    raw_answer = (response.text or "").strip()

    final_answer = clean_numeric_answer(raw_answer)

    return AnswerImageResponse(answer=final_answer)
