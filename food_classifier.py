import warnings
warnings.filterwarnings("ignore")

import os
import re

from transformers import AutoProcessor, AutoModelForImageClassification
from PIL import Image
import torch
import google.generativeai as genai

# ---------- GEMINI CONFIG ----------
GEMINI_API_KEY = "AIzaSyAw-yxfyzlG5Vn_HW5lO-INKC3xjBdA5jw"

if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is not set")

genai.configure(api_key=GEMINI_API_KEY)

# ---------- LOAD MODELS ----------
MODEL1_NAME = "google/vit-base-patch16-224-in21k"
MODEL2_NAME = "therealcyberlord/vit-indian-food"

processor1 = AutoProcessor.from_pretrained(MODEL1_NAME)
model1 = AutoModelForImageClassification.from_pretrained(MODEL1_NAME)

processor2 = AutoProcessor.from_pretrained(MODEL2_NAME)
model2 = AutoModelForImageClassification.from_pretrained(MODEL2_NAME)


def _predict(processor, model, image):
    inputs = processor(images=image, return_tensors="pt")
    with torch.no_grad():
        outputs = model(**inputs)
    logits = outputs.logits
    probs = torch.softmax(logits, dim=1)
    top_prob, top_idx = torch.max(probs, dim=1)
    label = model.config.id2label[top_idx.item()]
    return label, float(top_prob.item())


def classify_food(image):
    label1, prob1 = _predict(processor1, model1, image)
    label2, prob2 = _predict(processor2, model2, image)

    if prob2 > prob1:
        return {
            "label": label2,
            "confidence": prob2,
            "model_used": "Indian Food Classifier",
        }
    else:
        return {
            "label": label1,
            "confidence": prob1,
            "model_used": "ViT General Model",
        }


def get_food_nutrients(food_name):
    try:
        prompt = f"""
You are a nutrition information provider.
Provide nutritional information for 1 plate (250g) of {food_name}.

### Requirements
Return ONLY this:
- Calories: [value]
- Protein: [value]
- Carbs: [value]
- Fat: [value]
- Fiber: [value]
"""
        model_gemini = genai.GenerativeModel("gemini-2.5-flash")
        result = model_gemini.generate_content(prompt)
        nutrients = (result.text or "").strip()
        return nutrients
    except Exception as error:
        print(f"[Error] Failed to fetch nutrients: {error}")
        return "Nutritional data unavailable"


def parse_nutrients_text(nutrients_text):
    numeric = {}
    if not nutrients_text:
        return numeric

    def find(pattern):
        match = re.search(pattern, nutrients_text, re.IGNORECASE)
        if match:
            try:
                return float(match.group(1))
            except:
                return None
        return None

    calories = find(r"Calories:\s*([\d.]+)")
    protein = find(r"Protein:\s*([\d.]+)")
    carbs = find(r"Carbs:\s*([\d.]+)")
    fat = find(r"Fat:\s*([\d.]+)")
    fiber = find(r"Fiber:\s*([\d.]+)")

    if calories is not None: numeric["calories"] = calories
    if protein is not None: numeric["protein_g"] = protein
    if carbs is not None: numeric["carbs_g"] = carbs
    if fat is not None: numeric["fat_g"] = fat
    if fiber is not None: numeric["fiber_g"] = fiber

    return numeric


# ⭐⭐⭐ ADDITION 1 — HEALTH CLASSIFIER ⭐⭐⭐
def classify_health(food_name: str) -> str:
    name = food_name.lower()

    healthy = [
        "salad", "fruit", "idli", "upma", "oats", "sambar",
        "dal", "khichdi", "sprouts", "grilled chicken"
    ]

    moderate = [
        "paneer", "paneer curry", "paneer masala", "veg biryani",
        "chicken biryani", "dosa", "rice", "chapathi", "curry"
    ]

    unhealthy = [
        "burger", "pizza", "fries", "fried rice",
        "samosa", "pakoda", "ice cream", "cake", "pani puri"
    ]

    if any(x in name for x in healthy):
        return "Healthy"
    if any(x in name for x in unhealthy):
        return "Unhealthy"
    if any(x in name for x in moderate):
        return "Moderate"

    return "Moderate"  # fallback


def analyze_cooked_meal(image_file):
    if isinstance(image_file, str):
        image = Image.open(image_file).convert("RGB")
    else:
        image = Image.open(image_file.stream).convert("RGB")

    classification = classify_food(image)

    nutrients_text = get_food_nutrients(classification["label"])
    numeric = parse_nutrients_text(nutrients_text)

    # ⭐⭐⭐ ADDITION 2 — ADD HEALTH STATUS ⭐⭐⭐
    return {
        "food_name": classification["label"],
        "confidence": classification["confidence"],
        "model_used": classification["model_used"],
        "nutrients_text": nutrients_text,
        "numeric": numeric,
        "health_status": classify_health(classification["label"]),
    }


if __name__ == "_main_":
    path = input("Enter image path: ").strip()
    res = analyze_cooked_meal(path)
    print(res)