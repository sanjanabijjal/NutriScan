# health_scoring.py
def compute_health_score(nutrients, user_profile):
    score = 100.0
    reasons = []
    sodium = nutrients.get('sodium_mg', 0.0)
    sugars = nutrients.get('sugars_g', 0.0)
    carbs = nutrients.get('carbs_g', 0.0)
    sat = nutrients.get('sat_fat_g', 0.0)
    cal = nutrients.get('calories', 0.0)

    conds = [c.strip().lower() for c in user_profile.get('health_conditions', [])]

    sodium_pen = min(60, (sodium / 2000.0) * 60)
    sugar_pen = min(40, (sugars / 50.0) * 40)
    sat_pen = min(30, (sat / 20.0) * 30)
    cal_pen = min(20, (cal / 800.0) * 20)

    if 'hypertension' in conds:
        sodium_pen *= 1.5
        reasons.append("Hypertension: sodium is critical")
    if 'diabetes' in conds:
        sugar_pen *= 1.5
        carbs_pen = min(30, (carbs / 80.0) * 30)
        sugar_pen += carbs_pen
        reasons.append("Diabetes: sugar and carbs are critical")

    score -= (sodium_pen + sugar_pen + sat_pen + cal_pen)
    score = max(0, min(100, score))

    if score >= 75:
        verdict = "Good to consume"
    elif score >= 50:
        verdict = "Moderate — consider portion control"
    else:
        verdict = "Not recommended"

    offenders = []
    if sodium >= 500:
        offenders.append(f"High sodium: {int(sodium)} mg per serving")
    if sugars >= 20:
        offenders.append(f"High sugar: {sugars} g per serving")
    if sat >= 5:
        offenders.append(f"High saturated fat: {sat} g per serving")
    if cal >= 500:
        offenders.append(f"High calories: {cal} kcal per serving")
    reasons.extend(offenders)

    return {"score": int(score), "verdict": verdict, "reasons": reasons}
