# nutrition_service.py
import os
import requests
import pandas as pd
from rapidfuzz import process, fuzz
import sqlite3
import json
from pathlib import Path
from typing import Optional, Dict, Any

# config
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CACHE_DB = PROJECT_ROOT / "data" / "nutrition_cache.db"  # SQLite cache
LOCAL_CSV = PROJECT_ROOT / "data" / "nutrition_lookup.csv"  # optional manual CSV to seed cache
FDC_API_KEY = os.environ.get("6NOVvqEiBCzEAAObtTfEOr8mUQ12hmp8tsmkcTi4", "")  # set this env var with your key
FDC_SEARCH_URL = "https://api.nal.usda.gov/fdc/v1/foods/search"

# create cache DB if not exists
def init_db():
    conn = sqlite3.connect(CACHE_DB)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS nutrition_cache (
            id INTEGER PRIMARY KEY,
            key_name TEXT UNIQUE,
            canonical_name TEXT,
            source TEXT,
            data_json TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

# load local CSV to seed
def seed_from_csv():
    if not LOCAL_CSV.exists():
        return
    df = pd.read_csv(LOCAL_CSV)
    conn = sqlite3.connect(CACHE_DB)
    for _, row in df.iterrows():
        key_name = row['food_name'].lower().strip()
        payload = row.to_dict()
        # store as JSON string
        try:
            conn.execute(
                "INSERT OR IGNORE INTO nutrition_cache (key_name, canonical_name, source, data_json) VALUES (?, ?, ?, ?)",
                (key_name, key_name, "local_csv", json.dumps(payload))
            )
        except Exception as e:
            print("seed error", e)
    conn.commit()
    conn.close()

seed_from_csv()

# helper: get all cache keys for fuzzy matching
def get_cache_keys():
    conn = sqlite3.connect(CACHE_DB)
    cur = conn.cursor()
    cur.execute("SELECT key_name, canonical_name FROM nutrition_cache")
    rows = cur.fetchall()
    conn.close()
    return {r[0]: r[1] for r in rows}

# fuzzy match function
def fuzzy_match(query, choices, limit=5):
    # choices: dict key->canonical
    results = process.extract(query, choices.keys(), scorer=fuzz.WRatio, limit=limit)
    # results: list of (choice_key, score, idx)
    return results

# USDA FDC search fallback
def query_usda_fdc(query, pageSize=5):
    if not FDC_API_KEY:
        return []
    params = {
        "api_key": FDC_API_KEY,
        "query": query,
        "pageSize": pageSize
    }
    r = requests.get(FDC_SEARCH_URL, params=params, timeout=10)
    if r.status_code != 200:
        print("FDC error", r.status_code, r.text)
        return []
    data = r.json()
    foods = data.get("foods", [])
    results = []
    for f in foods:
        # extract nutrient values by nutrient id/name
        nutrients = {nut['nutrientName']: nut.get('value') for nut in f.get('foodNutrients', [])}
        results.append({
            "description": f.get("description"),
            "fdcId": f.get("fdcId"),
            "brandOwner": f.get("brandOwner"),
            "dataType": f.get("dataType"),
            "nutrients": nutrients
        })
    return results

# normalize nutrients to our keys per 100g: calories, protein, carbs, fat, sugar, sodium (mg)
def normalize_usda_nutrients(nutrients_dict) -> Dict[str, Optional[float]]:
    # nutrient names vary; check common names:
    def pick(keys):
        for k in keys:
            if k in nutrients_dict and nutrients_dict[k] is not None:
                return nutrients_dict[k]
        return None

    energy = pick(["Energy", "Energy (kcal)", "Calories", "kcal"]) or pick(["Energy (kcal)"])
    protein = pick(["Protein"])
    carbs = pick(["Carbohydrate, by difference", "Carbohydrate"])
    fat = pick(["Total lipid (fat)", "Total fat"])
    sugar = pick(["Sugars, total including NLEA","Sugars, total"])
    sodium = pick(["Sodium, Na", "Sodium"])

    # convert if energy is in kJ? (FDC usually returns kcal)
    return {
        "calories": float(energy) if energy is not None else None,
        "protein": float(protein) if protein is not None else None,
        "carbs": float(carbs) if carbs is not None else None,
        "fat": float(fat) if fat is not None else None,
        "sugar": float(sugar) if sugar is not None else None,
        "sodium": float(sodium) if sodium is not None else None
    }

# write to cache
def cache_result(key_name, canonical_name, source, data_dict):
    conn = sqlite3.connect(CACHE_DB)
    conn.execute("INSERT OR REPLACE INTO nutrition_cache (key_name, canonical_name, source, data_json) VALUES (?, ?, ?, ?)",
                 (key_name, canonical_name, source, json.dumps(data_dict)))
    conn.commit()
    conn.close()

# get from cache exact
def get_from_cache_exact(key_name):
    conn = sqlite3.connect(CACHE_DB)
    cur = conn.cursor()
    cur.execute("SELECT canonical_name, source, data_json FROM nutrition_cache WHERE key_name = ?", (key_name.lower(),))
    row = cur.fetchone()
    conn.close()
    if row:
        return {"canonical_name": row[0], "source": row[1], "data": json.loads(row[2])}
    return None

# main API: get nutrition by query (food_name predicted by model)
def get_nutrition_for(food_name: str, fuzzy_threshold=80) -> Dict[str, Any]:
    k = food_name.lower().strip()
    # 1. exact local cache
    res = get_from_cache_exact(k)
    if res:
        return {"found": True, "method": "cache_exact", "canonical": res['canonical_name'], "source": res['source'], "nutrition": res['data']}

    # 2. fuzzy match against local cache keys
    keys = get_cache_keys()
    if keys:
        matches = fuzzy_match(k, keys, limit=5)
        if matches:
            best_choice, score, _ = matches[0]  # best candidate (choice is key)
            if score >= fuzzy_threshold:
                # return cached
                cached = get_from_cache_exact(best_choice)
                if cached:
                    return {"found": True, "method": "cache_fuzzy", "canonical": cached['canonical_name'], "score": score, "source": cached['source'], "nutrition": cached['data']}
    # 3. query USDA FDC fallback
    usda_results = query_usda_fdc(food_name, pageSize=5)
    if usda_results:
        # pick top result or perform local fuzzy match on description
        top = usda_results[0]
        norm = normalize_usda_nutrients(top.get("nutrients", {}))
        # store in cache keyed by provided food_name
        cache_result(k, top.get("description"), "usda_fdc", norm)
        return {"found": True, "method": "usda", "canonical": top.get("description"), "source": "usda_fdc", "nutrition": norm}

    # 4. nothing found
    return {"found": False, "method": "none", "nutrition": None}

# quick test
if __name__ == "__main__":
    print(get_nutrition_for("pizza"))
