# test_client.py
import requests
import json

BASE = "http://127.0.0.1:5001"

def signup(username="sanjana", password="test123"):
    url = f"{BASE}/signup"
    payload = {
        "username": username,
        "password": password,
        "profile": {
            "name": "Sanjana",
            "age": 21,
            "gender": "F",
            "height_cm": 160,
            "weight_kg": 55,
            "health_conditions": ["diabetes"]
        }
    }
    r = requests.post(url, json=payload)
    print("signup:", r.status_code, r.text)
    return r

def scan_label(username="sanjana", image_path=r"D:\FoodAnalyzer\mylabel_fixed.png"):
    url = f"{BASE}/scan_label?username={username}"
    files = {"image": open(image_path, "rb")}
    r = requests.post(url, files=files)
    print("scan_label:", r.status_code)
    try:
        print(json.dumps(r.json(), indent=2))
    except Exception as e:
        print("Response not JSON:", r.text)
    return r

def history(username="sanjana"):
    url = f"{BASE}/history/{username}"
    r = requests.get(url)
    print("history:", r.status_code)
    print(r.text)

if __name__ == "__main__":
    signup()              # run once to create user (ignore error if user exists)
    scan_label()          # upload the file and print JSON result
    history()             # show saved scans
