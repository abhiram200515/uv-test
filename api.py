import logging
from typing import Literal

from fastapi import FastAPI, HTTPException  # pyright: ignore[reportMissingImports]
from pydantic import BaseModel, Field, ValidationError  # pyright: ignore[reportMissingImports]
from google import genai
from google.genai.errors import APIError  # pyright: ignore[reportMissingImports]

try:
    import dotenv  # pyright: ignore[reportMissingImports]
except ImportError:
    dotenv = None

if dotenv is not None:
    dotenv.load_dotenv()

app = FastAPI()
client = genai.Client()
types = genai.types
logger = logging.getLogger(__name__)

# What the caller SENDS to us
class Review(BaseModel):
    text: str
    service: Literal["dining", "delivery"] = "dining"

# What Gemini gives back, and what we SEND to the caller.
# We keep it small on purpose -> fewer tokens used.
class Analysis(BaseModel):
    label: Literal["positive", "negative", "neutral"]
    score: int = Field(ge=1, le=5)
    themes: list[str] = Field(min_length=1)

@app.post("/analyze")
def analyze(review: Review):
    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=(
                "Analyze this customer review, considering every point it makes.\n"
                f"Service category (context only): {review.service}.\n"
                "label must be 'positive', 'negative', or 'neutral'. When the "
                "review contains both positive and negative points, use neutral "
                "and weigh both sides.\n"
                "score must be an integer from 1 (very bad) to 5 (very good) "
                "for the overall experience, weighing all points.\n"
                "themes must be a non-empty JSON array containing EVERY distinct "
                "subject clearly discussed in the review. Use one lowercase "
                "word per theme, with no duplicates. Base themes on the review "
                "text, not the selected service category. For example, "
                "'the food was great but ambience and maintenance were poor' "
                "-> ['food', 'ambience', 'maintenance']; 'delivery was late' "
                "-> ['delivery']; 'too expensive' -> ['price'].\n"
                f"Review: {review.text}"
            ),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=Analysis,
            ),
        )
    except APIError as error:
        logger.warning("Gemini analysis request failed with status %s", error.code)
        if error.code == 429:
            raise HTTPException(
                status_code=503,
                detail="The analysis service is busy or rate-limited. Wait briefly and try again.",
            ) from error
        if error.code in {500, 502, 503, 504}:
            raise HTTPException(
                status_code=503,
                detail="The analysis service is temporarily unavailable. Please try again.",
            ) from error
        if error.code in {401, 403}:
            raise HTTPException(
                status_code=502,
                detail="The analysis service could not authenticate. Check its API credentials.",
            ) from error
        raise HTTPException(
            status_code=502,
            detail="The analysis service could not process this review.",
        ) from error

    try:
        return Analysis.model_validate(response.parsed)
    except ValidationError as error:
        logger.warning("Gemini returned an invalid analysis response")
        raise HTTPException(
            status_code=502,
            detail="The analysis service returned an invalid result. Please try again.",
        ) from error