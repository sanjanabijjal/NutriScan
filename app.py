# app.py
from flask import Flask, request, jsonify
from flask_cors import CORS  
from db import (
    init_db,
    get_user_by_username,
    get_user_by_id,
    save_scan,
    get_scans_for_user,
    update_user_profile,      # ⬅️ add this
)

from auth import signup, login
from ocr_worker import run_ocr_and_normalize
from health_scoring import compute_health_score
import os
from werkzeug.utils import secure_filename
from food_classifier import analyze_cooked_meal


UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
CORS(
    app,
    resources={r"/*": {"origins": "*"}}
)
init_db()

@app.route("/signup", methods=["POST"])
def route_signup():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    profile = data.get('profile', {})
    ok, res = signup(username, password, profile)
    if not ok:
        return jsonify({"success": False, "error": res}), 400
    return jsonify({"success": True, "user": res})

@app.route("/login", methods=["POST"])
def route_login():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    ok, res = login(username, password)
    if not ok:
        return jsonify({"success": False, "error": res}), 401
    return jsonify({"success": True, "user": res})
@app.route("/profile", methods=["POST"])
def route_profile():
    """
    Update the health profile for an existing user.
    Frontend sends:
      {
        "username": "sanjanaabijjal",
        "profile": {
            "dob": "2004-05-21",
            "gender": "Female",
            "height_cm": 150,
            "weight_kg": 43,
            "health_conditions": ["diabetes", "hypertension"],
            "allergies": ["peanuts"]
        }
      }
    """
    data = request.json or {}
    username = data.get("username")
    profile = data.get("profile", {})

    if not username:
        return jsonify({"success": False, "error": "username required"}), 400

    user = get_user_by_username(username)
    if not user:
        return jsonify({"success": False, "error": "user not found"}), 404

    # This function will actually write into the DB (see db.py section)
    update_user_profile(user["id"], profile)

    return jsonify({"success": True})


@app.route("/scan_label", methods=["POST"])
def route_scan_label():
    if 'image' not in request.files:
        return jsonify({"success": False, "error": "No image provided"}), 400
    file = request.files['image']
    username = request.form.get('username') or request.args.get('username')
    if not username:
        return jsonify({"success": False, "error": "username required"}), 400
    user = get_user_by_username(username)
    if not user:
        return jsonify({"success": False, "error": "user not found"}), 404

    filename = secure_filename(file.filename)
    save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(save_path)

    parsed, numeric = run_ocr_and_normalize(save_path)

    profile = {"health_conditions": user.get('health_conditions', [])}
    verdict = compute_health_score(numeric, profile)

    save_scan(user['id'], filename, parsed, numeric, verdict['score'], verdict['verdict'], verdict['reasons'])

    return jsonify({
        "success": True,
        "parsed": parsed,
        "numeric": numeric,
        "score": verdict['score'],
        "verdict": verdict['verdict'],
        "reasons": verdict['reasons']
    })

@app.route("/api/cooked-meal", methods=["POST"])
def cooked_meal():
    if "image" not in request.files:
        return jsonify({"error": "No image file provided, expected field 'image'."}), 400

    image_file = request.files["image"]

    try:
        result = analyze_cooked_meal(image_file)
        return jsonify(result), 200
    except Exception as e:
        print("Cooked meal error:", e)
        return jsonify({"error": "Failed to analyze cooked meal"}), 500

@app.route("/history/<username>", methods=["GET"])
def route_history(username):
    user = get_user_by_username(username)
    if not user:
        return jsonify({"success": False, "error": "User not found"}), 404
    scans = get_scans_for_user(user['id'])
    return jsonify({"success": True, "scans": scans})

if __name__ == "__main__":
    app.run(debug=True, port=5001)
