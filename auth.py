# auth.py
from db import create_user, get_user_by_username, verify_password

def signup(username, password, profile=None):
    user, err = create_user(username, password, profile)
    if user is None:
        return False, err
    return True, user

def login(username, password):
    ok, user = verify_password(username, password)
    if not ok:
        return False, "Invalid credentials"
    return True, user
