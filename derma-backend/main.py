from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
import cv2
import numpy as np
import io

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

def preprocess_image(image_bytes: bytes) -> bytes:
    check_valid_image(image_bytes)
    img_array = check_face_detected(image_bytes)
    check_image_quality(img_array)
    return normalize_image(image_bytes)

@app.post("/analyze")
async def analyze(image: UploadFile = File(...)):
    contents = await image.read()
    processed = preprocess_image(contents)  # Step 2
    # Step 3 onwards goes here
    return {"status": "ok"}
