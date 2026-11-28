# utils.py
import re

def parse_number_from_string(s):
    if not s:
        return None
    s = str(s).lower().strip()
    s = s.replace(',', '')
    m = re.search(r'(\d+\.?\d*)', s)
    if not m:
        return None
    try:
        val = float(m.group(1))
    except:
        return None
    if 'mg' in s:
        return {"value": val, "unit": "mg"}
    if 'g' in s:
        return {"value": val, "unit": "g"}
    if 'cal' in s or 'kcal' in s or 'calories' in s:
        return {"value": val, "unit": "kcal"}
    return {"value": val, "unit": None}

def normalize_parsed(parsed):
    out = {
        "calories": 0.0,
        "sodium_mg": 0.0,
        "carbs_g": 0.0,
        "sugars_g": 0.0,
        "protein_g": 0.0,
        "sat_fat_g": 0.0
    }
    if 'calories' in parsed and parsed['calories']:
        n = parse_number_from_string(parsed['calories'])
        if n and (n['unit']=='kcal' or n['unit'] is None):
            out['calories'] = float(n['value'])
    if 'sodium' in parsed and parsed['sodium']:
        n = parse_number_from_string(parsed['sodium'])
        if n:
            if n['unit']=='mg':
                out['sodium_mg'] = float(n['value'])
            elif n['unit']=='g':
                out['sodium_mg'] = float(n['value']) * 1000.0
            else:
                out['sodium_mg'] = float(n['value'])
    for key in ['total_carbohydrate','carbohydrate','carbs']:
        if key in parsed and parsed[key]:
            n = parse_number_from_string(parsed[key])
            if n:
                if n['unit']=='g' or n['unit'] is None:
                    out['carbs_g'] = float(n['value'])
                elif n['unit']=='mg':
                    out['carbs_g'] = float(n['value'])/1000.0
                break
    if 'sugars' in parsed and parsed['sugars']:
        n = parse_number_from_string(parsed['sugars'])
        if n:
            out['sugars_g'] = float(n['value'])
    if 'protein' in parsed and parsed['protein']:
        n = parse_number_from_string(parsed['protein'])
        if n:
            out['protein_g'] = float(n['value'])
    if 'saturated_fat' in parsed and parsed['saturated_fat']:
        n = parse_number_from_string(parsed['saturated_fat'])
        if n:
            out['sat_fat_g'] = float(n['value'])
        if out['calories'] == 0.0 and parsed.get('raw_text'):
            raw = parsed.get('raw_text')
        import re
        m = re.search(r'calori(?:es|c)\s*[:\s]?\s*(\d{2,4})', raw, flags=re.IGNORECASE)
        if m:
            out['calories'] = float(m.group(1))        
    return out
