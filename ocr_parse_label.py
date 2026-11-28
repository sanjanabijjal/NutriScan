# ocr_parse_label.py
import cv2
import pytesseract
from pytesseract import Output
import re
from PIL import Image, ImageOps
import numpy as np
from pathlib import Path
import traceback

# <-- EDIT this path if tesseract is installed elsewhere on your machine:
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

def preprocess_for_ocr(img_path, scale=2.0):
    """Read image, upscale, convert to grayscale, apply CLAHE and adaptive threshold."""
    img = cv2.imread(str(img_path))
    if img is None:
        raise FileNotFoundError(f"{img_path} not found or unreadable by OpenCV")
    h, w = img.shape[:2]
    img_up = cv2.resize(img, (int(w*scale), int(h*scale)), interpolation=cv2.INTER_LINEAR)
    gray = cv2.cvtColor(img_up, cv2.COLOR_BGR2GRAY)

    # CLAHE (contrast limited adaptive histogram equalization)
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8))
    gray_clahe = clahe.apply(gray)

    # Adaptive thresholding (binarize)
    th = cv2.adaptiveThreshold(gray_clahe,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                               cv2.THRESH_BINARY,11,2)

    # Small morphological closing to join text pieces
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3,3))
    closed = cv2.morphologyEx(th, cv2.MORPH_CLOSE, kernel, iterations=1)

    return img_up, gray_clahe, closed

def ocr_and_parse(img_path):
    """
    Run OCR with preprocessing and parse typical nutrition fields.
    Returns a dict with found fields (may be empty if nothing found).
    """
    try:
        img_path = Path(img_path)
        if not img_path.exists():
            raise FileNotFoundError(f"{img_path} not found")

        # Preprocess
        img_col, gray, bin_img = preprocess_for_ocr(img_path, scale=2.0)

        # OCR configurations
        config_block = r'--oem 3 --psm 6'   # assume a uniform block of text
        config_auto  = r'--oem 3 --psm 1'   # auto page segmentation

        # Two OCR passes
        try:
            text_block = pytesseract.image_to_string(bin_img, config=config_block)
        except Exception:
            text_block = ""
        try:
            text_auto = pytesseract.image_to_string(gray, config=config_auto)
        except Exception:
            text_auto = ""

        raw_text = (text_block + "\n" + text_auto).strip()
        raw_text_low = raw_text.lower()

        # Get structured word boxes (helps reconstruct lines)
        try:
            data = pytesseract.image_to_data(bin_img, output_type=Output.DICT, config=config_block)
        except Exception:
            data = None

        parsed = {}

        # Patterns (lowercase, simple)
        patterns = {
           "total_fat": r"(?:total fat)\s*[:\s]?\s*(\d+\.?\d*\s*g|\d+)",
            "saturated_fat": r"(?:saturated fat)\s*[:\s]?\s*(\d+\.?\d*\s*g|\d+)",
            "trans_fat": r"(?:trans fat)\s*[:\s]?\s*(\d+\.?\d*\s*g|\d+)",
            "cholesterol": r"(?:cholesterol)\s*[:\s]?\s*(\d+\.?\d*\s*mg|\d+)",
            "sodium": r"(?:sodium)\s*[:\s]?\s*(\d+\.?\d*\s*mg|\d+)",
            "total_carbohydrate": r"(?:total carbohydrate|total carbs|total carbohydrate)\s*[:\s]?\s*(\d+\.?\d*\s*g|\d+)",
            "dietary_fiber": r"(?:dietary fiber|fiber)\s*[:\s]?\s*(\d+\.?\d*\s*g|\d+)",
            "sugars": r"(?:total sugars|sugars)\s*[:\s]?\s*(\d+\.?\d*\s*g|\d+)",
            "protein": r"(?:protein)\s*[:\s]?\s*(\d+\.?\d*\s*g|\d+)"

        }

        # Try regex on the combined raw_text first
        for key, pat in patterns.items():
            m = re.search(pat, raw_text_low)
            if m:
                parsed[key] = m.group(1).strip()

        # If some fields missing, reconstruct lines from image_to_data and scan each line
        if data:
            # Build lines using line_num and word text
            lines = {}
            n = len(data['level'])
            for i in range(n):
                word = data['text'][i].strip()
                if not word:
                    continue
                line_num = data['line_num'][i]
                lines.setdefault(line_num, []).append(word)
            # scan lines
            for ln in sorted(lines.keys()):
                line_text = " ".join(lines[ln])
                line_low = line_text.lower()
                # attempt to match each missing pattern within the line
                for key, pat in patterns.items():
                    if key in parsed:
                        continue
                    if re.search(key.replace("_", " "), line_low) or any(k in line_low for k in [key.split("_")[0]]):
                        m = re.search(r'(\d+\.?\d*\s*(?:mg|g|kcal|cal)?)', line_low)
                        if m:
                            parsed[key] = m.group(1).strip()
                        else:
                            # fallback: any digits
                            m2 = re.search(r'(\d{1,4})', line_low)
                            if m2:
                                parsed[key] = m2.group(1)

        # Ingredients detection: look for a line containing 'ingredient'
        ingr = None
        for line in raw_text.splitlines():
            if 'ingredient' in line.lower():
                # take text after colon or after the word
                t = line.lower()
                idx = t.find('ingredient')
                candidate = line[idx:]
                candidate = re.sub(r'ingredient[s]?:?\s*', '', candidate, flags=re.I).strip()
                if candidate:
                    ingr = candidate
                    break
        if ingr:
            parsed['ingredients'] = ingr

        # Always include raw_text in results for debugging
        parsed['raw_text'] = raw_text.strip()

        return parsed

    except Exception as e:
        print("ERROR inside ocr_and_parse:", str(e))
        traceback.print_exc()
        # Ensure we return a dict even on error
        return {"error": str(e)}

if __name__ == "__main__":
    # Change this to your actual file name (mylabel.png or mylabel.jpg)
    img_path = "mylabel_fixed.png"  # <-- set the exact filename you have in the folder

    print("Running improved OCR on:", img_path)
    results = ocr_and_parse(img_path)

    print("\n----- PARSED RESULTS -----")
    if not results:
        print("No fields parsed (empty dict).")
    else:
        # print keys in a useful order
        display_order = ["serving_size", "calories", "total_fat", "saturated_fat",
                         "trans_fat", "cholesterol", "sodium", "total_carbohydrate",
                         "dietary_fiber", "sugars", "protein", "ingredients", "raw_text", "error"]
        for k in display_order:
            if k in results:
                print(f"{k:20}: {results[k]}")
        # print any other keys
        for k, v in results.items():
            if k not in display_order:
                print(f"{k:20}: {v}")

    print("\nDone.")
