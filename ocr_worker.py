# ocr_worker.py (in backend/)
from ocr_parse_label import ocr_and_parse   # now in the same folder
from utils import normalize_parsed

def run_ocr_and_normalize(image_path):
    parsed = ocr_and_parse(image_path)  # returns dict of OCR strings + raw_text
    numeric = normalize_parsed(parsed)  # convert strings to numeric dict
    return parsed, numeric
