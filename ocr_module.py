# ocr_module.py
# Adapter wrapper so frontends (Streamlit) can import a stable API:
#    from ocr_module import read_label_text, parse_nutrition_from_text
#
# It will try to use any existing parser/ocr functions in this repo (ocr_worker, ocr_parse_label, etc).
# If not found it falls back to pytesseract + a simple regex parser.

import os
from pathlib import Path
import re

# try to use repo-provided functions (many projects use these names)
_read_fns = []
_parse_fns = []

# try imports (don't error if module missing)
try:
    # some projects define a function that reads image and returns text
    from ocr_worker import run_ocr_and_normalize  # name used earlier in this convo
    _read_fns.append(lambda p: run_ocr_and_normalize(p).get("raw_text") if isinstance(run_ocr_and_normalize(p), dict) else str(run_ocr_and_normalize(p)))
except Exception:
    pass

try:
    from ocr_parse_label import ocr_and_parse  # this may already run OCR+parse
    _read_fns.append(lambda p: ocr_and_parse(p).get("raw_text") if isinstance(ocr_and_parse(p), dict) else str(ocr_and_parse(p)))
    _parse_fns.append(lambda text: ocr_and_parse(None if text is None else text) if isinstance(ocr_and_parse(None), dict) else {"raw_text": text})
except Exception:
    # sometimes ocr_and_parse expects path; we will call it below if available
    try:
        from ocr_parse_label import ocr_and_parse as _ocr_and_parse_func
        _read_fns.append(lambda p: _ocr_and_parse_func(p).get("raw_text") if isinstance(_ocr_and_parse_func(p), dict) else str(_ocr_and_parse_func(p)))
        _parse_fns.append(lambda text: _ocr_and_parse_func(text) if isinstance(_ocr_and_parse_func(text), dict) else {"raw_text": text})
    except Exception:
        pass

try:
    # many repos include a small helper parse function
    from ocr_parse_label import parse_nutrition_from_text as _parse_func
    _parse_fns.append(lambda text: _parse_func(text))
except Exception:
    pass

# last resort: use pytesseract directly (requires pytesseract + pillow)
def _pytesseract_ocr(image_path):
    try:
        from PIL import Image
        import pytesseract
    except Exception as e:
        raise RuntimeError("No OCR backend found. Please ensure pytesseract and Pillow are installed or that repository parsing modules exist.") from e

    # If tesseract is not in PATH on Windows, set this here (adjust path if needed)
    # pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

    img = Image.open(image_path).convert("RGB")
    text = pytesseract.image_to_string(img)
    return text

# Simple fallback nutrition parser (regex-based)
def _simple_parse(text: str):
    if text is None:
        return {"raw_text": None, "nutrition": {}}
    t = text.lower()
    out = {"raw_text": text, "nutrition": {}}

    # helper: find first number with optional unit next to nutrient words
    def _find(patterns):
        for pat in patterns:
            m = re.search(pat, t, flags=re.I)
            if m:
                return m
        return None

    # numeric parser: extract number and unit mg/g/kcal
    num_re = r"(\d+(?:[\.,]\d+)?)\s*(k?cal|kcal|cal|mg|g|mcg)?"
    # common nutrient patterns (search around nutrient names)
    mapping = {
        "calories": [r"calories\s*[:\-]?\s*" + num_re, r"serving.*calories\s*[:\-]?\s*"+num_re],
        "total_fat": [r"total fat\s*[:\-]?\s*"+num_re],
        "saturated_fat": [r"saturated fat\s*[:\-]?\s*"+num_re],
        "trans_fat": [r"trans fat\s*[:\-]?\s*"+num_re, r"trans-fat\s*[:\-]?\s*"+num_re],
        "cholesterol": [r"cholesterol\s*[:\-]?\s*"+num_re],
        "sodium": [r"sodium\s*[:\-]?\s*"+num_re],
        "total_carbohydrate": [r"total carbohydrate\s*[:\-]?\s*"+num_re, r"total carb(?:ohydrate|s)?\s*[:\-]?\s*"+num_re, r"carbohydrate\s*[:\-]?\s*"+num_re, r"carbs\s*[:\-]?\s*"+num_re],
        "dietary_fiber": [r"dietary fiber\s*[:\-]?\s*"+num_re, r"fiber\s*[:\-]?\s*"+num_re],
        "sugars": [r"sugars\s*[:\-]?\s*"+num_re, r"total sugars\s*[:\-]?\s*"+num_re],
        "protein": [r"protein\s*[:\-]?\s*"+num_re],
    }

    def _normalize_number(num_str):
        return float(num_str.replace(",", "."))
    for key, patterns in mapping.items():
        m = _find(patterns)
        if m:
            val = m.group(1)
            unit = m.group(2)
            try:
                valf = _normalize_number(val)
            except Exception:
                valf = None
            # normalize common units
            if unit:
                u = unit.lower()
                if u in ("mg",):
                    normalized = {"value": valf, "unit": "mg"}
                elif u in ("g",):
                    normalized = {"value": valf, "unit": "g"}
                elif u in ("kcal","cal","calories","kcal"):
                    normalized = {"value": valf, "unit": "kcal"}
                else:
                    normalized = {"value": valf, "unit": u}
            else:
                normalized = {"value": valf, "unit": None}
            out["nutrition"][key] = normalized["value"] if normalized["unit"] is None else f"{normalized['value']}{normalized['unit']}"
    return out

# Public functions:

def read_label_text(image_path: str) -> str:
    """
    Return raw OCR text for the supplied image path.
    Tries repo functions first, falls back to pytesseract.
    """
    p = Path(image_path)
    if not p.exists():
        raise FileNotFoundError(f"{image_path} not found")

    # call repo-provided read fns (first working)
    for fn in _read_fns:
        try:
            txt = fn(str(p))
            if txt and isinstance(txt, str):
                return txt
            # if returns dict with raw_text:
            if isinstance(txt, dict) and "raw_text" in txt:
                return txt["raw_text"]
        except Exception:
            continue

    # try calling ocr_and_parse from ocr_parse_label (if available)
    try:
        from ocr_parse_label import ocr_and_parse as _ocr_and_parse
        res = _ocr_and_parse(str(p))
        if isinstance(res, dict) and "raw_text" in res:
            return res["raw_text"]
        # some ocr_and_parse returns string directly
        if isinstance(res, str):
            return res
    except Exception:
        pass

    # fallback to direct pytesseract
    return _pytesseract_ocr(str(p))


def parse_nutrition_from_text(text: str):
    """
    Parse text into a dictionary:
      { "product_name": ..., "nutrition": {nutrient: value_or_string}, "raw_text": text }
    Will call repo parser when available, otherwise uses a simple regex-based parse.
    """
    # if repo parse functions exist, try them
    for fn in _parse_fns:
        try:
            parsed = fn(text)
            if isinstance(parsed, dict):
                # ensure keys exist
                parsed.setdefault("raw_text", text)
                parsed.setdefault("nutrition", parsed.get("nutrition", {}))
                parsed.setdefault("product_name", parsed.get("product_name", None))
                return parsed
        except Exception:
            continue

    # try ocr_parse_label.parse_nutrition (common name)
    try:
        from ocr_parse_label import parse_nutrition
        p = parse_nutrition(text)
        if isinstance(p, dict):
            p.setdefault("raw_text", text)
            return p
    except Exception:
        pass

    # fallback simple parser
    return _simple_parse(text)
