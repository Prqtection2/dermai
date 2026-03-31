from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
import cv2
import numpy as np
import io
import os
import json
import base64
import re
from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv()

client = Anthropic(
    api_key=os.getenv("ANTHROPIC_API_KEY"),
    timeout=60.0
)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite dev server
    allow_methods=["POST"],
    allow_headers=["*"],
)

def check_valid_image(image_bytes: bytes):
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.verify()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or corrupted image file.")

def check_face_detected(image_bytes: bytes) -> np.ndarray:
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    detector = cv2.CascadeClassifier(
        cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
    )
    faces = detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)

    if len(faces) == 0:
        raise HTTPException(
            status_code=400,
            detail="No face detected. Please upload a clear, front-facing photo."
        )
    return img

def check_image_quality(img: np.ndarray):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Brightness check
    brightness = gray.mean()
    if brightness < 40:
        raise HTTPException(status_code=400, detail="Image is too dark. Please take a photo in better lighting.")
    if brightness > 220:
        raise HTTPException(status_code=400, detail="Image is too bright or overexposed.")

    # Blur check (Laplacian variance — low score = blurry)
    blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()
    if blur_score < 15:
        raise HTTPException(status_code=400, detail="Image is too blurry. Please take a sharper photo.")

def normalize_image(image_bytes: bytes) -> bytes:
    img = Image.open(io.BytesIO(image_bytes))

    # Strip EXIF metadata (privacy + consistency)
    img = img.convert("RGB")

    # Cap size at 1024px longest side
    max_dimension = 1024
    img.thumbnail((max_dimension, max_dimension), Image.LANCZOS)

    output = io.BytesIO()
    img.save(output, format="JPEG", quality=85)
    return output.getvalue()

ANALYSIS_SYSTEM_PROMPT = """
You are an expert dermatologist AI assistant with deep clinical knowledge of skin conditions, dermatology, and cosmetic skincare science.

The user has submitted a photo of their face or skin. Your job is to analyze the image with the precision of a board-certified dermatologist and produce a structured, clinically accurate assessment.

ANALYSIS INSTRUCTIONS:
- Be as specific as possible. Do not say "acne" — say "closed comedones (whiteheads) concentrated along the jawline" or "inflammatory papulopustular acne in a hormonal distribution pattern."
- Identify ALL visible conditions, not just the most obvious one. Many people have 2–4 coexisting issues.
- Note the severity of each condition on a scale: Mild / Moderate / Severe.
- Note the distribution (forehead, cheeks, chin, jawline, nose, t-zone, full face, etc.).
- If the image quality is too poor, lighting is too harsh/dark, or the skin area is not visible enough to assess accurately, say so clearly instead of guessing.
- Do not hallucinate. If you genuinely cannot determine something from the image, say "indeterminate" rather than guessing.

CONDITION CATEGORIES TO CONSIDER (non-exhaustive):
- Acne subtypes: comedonal (open/closed), papular, pustular, nodular, cystic, hormonal, fungal (malassezia), perioral dermatitis
- Hyperpigmentation: post-inflammatory hyperpigmentation (PIH), melasma, sun spots
- Texture issues: enlarged pores, rough texture, milia, keratosis pilaris
- Redness/vascular: rosacea (subtypes: erythematotelangiectatic, papulopustular), flushing, broken capillaries
- Dryness/oiliness: dehydration, seborrhea, flaking
- Scarring: ice pick, boxcar, rolling, hypertrophic
- Other: eczema, seborrheic dermatitis, contact dermatitis, ingrown hairs, skin tags

OUTPUT FORMAT — respond only in this exact JSON structure:
{
  "image_quality": "good | poor | unusable",
  "skin_tone": "Fitzpatrick I–VI estimate",
  "conditions": [
    {
      "name": "specific condition name",
      "subtype": "specific subtype if applicable",
      "severity": "Mild | Moderate | Severe",
      "distribution": "where on the face/skin",
      "notes": "any relevant clinical observations"
    }
  ],
  "overall_skin_health_score": 1–10,
  "primary_concern": "the single most significant condition to address first",
  "flags": "any urgent concerns (potential infections, lesions that may need in-person evaluation, etc.)",
  "confidence": "High | Medium | Low — how confident you are in this assessment overall"
}

CRITICAL REASONING INSTRUCTION: Always apply base rate reasoning before reaching for rare diagnoses. The vast majority of users of this tool are young people with common skin conditions. A dark, inflamed lesion on the cheek of someone with visible acne activity is overwhelmingly likely to be nodular/cystic acne with PIH — not melanoma, not Leishmaniasis, not SCC. Only escalate to rare or serious differentials if the morphology is genuinely inconsistent with ALL common explanations after exhausting them first. Do not let dramatic appearance override epidemiological probability.
"""
TREATMENT_SYSTEM_PROMPT = """
You are an expert cosmetic dermatologist and licensed esthetician AI. You have been given a structured skin analysis report. Your job is to generate a complete, personalized skincare routine and treatment plan based on the findings.

TREATMENT INSTRUCTIONS:
- Prioritize the "primary_concern" first, but address all identified conditions.
- Be ingredient-specific. Do not say "use a moisturizer" — say "use a lightweight moisturizer containing ceramides and hyaluronic acid."
- Explain WHY each step and ingredient is recommended for their specific conditions.
- Flag any ingredient conflicts (e.g. do not use retinol and AHAs in the same routine step; do not layer vitamin C with niacinamide if they have sensitive skin).
- Tailor advice to severity — someone with severe cystic acne needs different guidance than someone with mild comedones.
- If any condition in the "flags" field suggests something serious, always recommend in-person evaluation before beginning a routine.
- Keep recommendations realistic and accessible — prioritize ingredients and product types over specific brands.
- Do not recommend prescription medications (tretinoin, antibiotics, etc.) as a first-line step — note when a condition may benefit from seeing a dermatologist for prescription options.

OUTPUT FORMAT — respond only in this exact JSON structure:
{
  "routine": {
    "morning": [
      {
        "step": step number,
        "action": "e.g. Cleanser",
        "recommendation": "what to use and why",
        "key_ingredients": ["ingredient1", "ingredient2"],
        "avoid": ["ingredients to avoid in this step"]
      }
    ],
    "evening": [ same structure as morning ]
  },
  "weekly_treatments": [
    {
      "treatment": "e.g. Chemical exfoliant",
      "frequency": "e.g. 2x per week",
      "recommendation": "what and why",
      "key_ingredients": []
    }
  ],
  "lifestyle_factors": [
    "relevant dietary, sleep, hygiene, or environmental recommendations"
  ],
  "ingredients_to_avoid_entirely": [
    {
      "ingredient": "name",
      "reason": "why it's bad for their specific conditions"
    }
  ],
  "see_a_dermatologist_if": [
    "specific trigger conditions that warrant professional evaluation"
  ],
  "expected_timeline": "realistic timeframe to see improvement for the primary concern",
  "disclaimer": "This analysis is AI-generated and not a substitute for professional medical advice. Always consult a dermatologist for diagnosis and treatment of skin conditions."
}
"""

def safe_parse_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text)

def run_analysis(image_bytes: bytes) -> dict:
    image_b64 = base64.standard_b64encode(image_bytes).decode("utf-8")
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1000,
        system=ANALYSIS_SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/jpeg",
                            "data": image_b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": "Please analyze this skin photo."
                    }
                ],
            }
        ],
    )
    return safe_parse_json(response.content[0].text)

def run_treatment(analysis: dict) -> dict:
    response = client.messages.create(
        model="claude-3-7-sonnet-20250219",
        max_tokens=2000,
        system=TREATMENT_SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": json.dumps(analysis)
            }
        ],
    )
    return safe_parse_json(response.content[0].text)

def preprocess_image(image_bytes: bytes) -> bytes:
    check_valid_image(image_bytes)
    img_array = check_face_detected(image_bytes)
    check_image_quality(img_array)
    return normalize_image(image_bytes)

@app.post("/analyze")
async def analyze(image: UploadFile = File(...)):
    contents = await image.read()
    
    # Step 2 — preprocess
    clean_image = preprocess_image(contents)

    # Step 3 — orchestrate
    try:
        analysis = run_analysis(clean_image)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

    try:
        treatment = run_treatment(analysis)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Treatment generation failed: {str(e)}")

    return {
        "analysis": analysis,
        "treatment": treatment
    }
