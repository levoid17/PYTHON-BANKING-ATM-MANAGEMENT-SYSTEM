import json
import os
import time
import hashlib
from datetime import datetime

MAX_ATTEMPTS = 6
LOCK_AFTER_ATTEMPTS = 3
LOCK_SECONDS = 60

def hash_password(password):
    return hashlib.sha256(password.encode('utf-8')).hexdigest()


def _users(data):
    return data.get("users", data)


def _is_blocked(user):
    return user.get("blocked", user.get("is_blocked", False))


def _set_blocked(user, value):
    if "blocked" in user:
        user["blocked"] = value
    else:
        user["is_blocked"] = value


def _password_matches(user, password):
    if "password" in user:
        return password == user["password"]

    password_hash = user.get("password_hash")
    if password_hash is None:
        return False
    return hashlib.sha256(password.encode("utf-8")).hexdigest() == password_hash


def check_new_password(password):
    if len(password) < 8:
        return "Password must be at least 8 characters long."

    has_upper = False
    has_lower = False
    has_digit = False

    for ahh in password:
        if ahh.isupper():
            has_upper = True
        elif ahh.islower():
            has_lower = True
        elif ahh.isdigit():
            has_digit = True

    if not has_upper:
        return "Password must contain an uppercase letter."
    if not has_lower:
        return "Password must contain a lowercase letter."
    if not has_digit:
        return "Password must contain a digit."

    return ""

def wait_if_locked(user, data, save_data):
    until = user.get("lockout_until")

    if until is None:
        return

    now_ts = datetime.now().timestamp()
    if now_ts >= until:
        user["lockout_until"] = None
        save_data(data)
        return

    print("Too many failed login attempts.")

    while True:
        left = int(until - datetime.now().timestamp())
        if left <= 0:
            break
        
        mins, secs = divmod(left, 60)
        print(f"Please wait: {mins:02d}:{secs:02d}")
        time.sleep(1)

    print("Please wait: 00:00")
    print("You may try again.")

    user["lockout_until"] = None
    save_data(data)

def login(data, save_data):
    while True:
        username = input("Username: ").strip()
        users = _users(data)

        if username not in users:
            print("Invalid username or password.")
            return None

        user = users[username]

        if _is_blocked(user):
            print("Maximum login attempts exceeded.")
            print("Your card has been blocked.")
            print("Please contact the bank administrator.")
            return None

        wait_if_locked(user, data, save_data)

        password = input("Password: ")
        hashed_input = hash_password(password)

        if _password_matches(user, password):
            user["password_hash"] = hashed_input
            user["password"] = password
            user["failed_attempts"] = 0
            user["lockout_until"] = None
            save_data(data)
            print(f"Successfully logged in. Welcome, {username}.")
            return username

        user["failed_attempts"] = user.get("failed_attempts", 0) + 1
        attempts = user["failed_attempts"]
        print("Incorrect password. Attempt: " + str(attempts) + "/" + str(MAX_ATTEMPTS))

        if attempts >= MAX_ATTEMPTS:
            _set_blocked(user, True)
            user["lockout_until"] = None
            save_data(data)
            print("Maximum login attempts exceeded.")
            print("Your card has been blocked.")
            print("Please contact the bank administrator.")
            return None

        if attempts == LOCK_AFTER_ATTEMPTS:
            user["lockout_until"] = datetime.now().timestamp() + LOCK_SECONDS
            save_data(data)
            continue

        save_data(data)

def change_password(data, username, save_data):
    user = _users(data)[username]

    current = input("Enter current password: ")
    if not _password_matches(user, current):
        print("Current password is incorrect.")
        return False

    new_password = input("Enter new password: ")

    message = check_new_password(new_password)
    if message != "":
        print("Password does not meet security requirements.")
        return False

    if new_password == user.get("password") or hash_password(new_password) == user.get("password_hash"):
        print("New password must be different from the old password.")
        return False

    confirm = input("Re-enter new password: ")
    if confirm != new_password:
        print("Passwords do not match.")
        return False

    new_password_hash = hash_password(new_password)
    user["password_hash"] = new_password_hash
    user["password"] = new_password
    save_data(data)
    print("Password changed successfully.")
    return True

if __name__ == "__main__":
    filename = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bank_data.json")

    def save_data(d):
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=4, ensure_ascii=False)

    def create_user_dict(raw_password):
        return {
            "password": raw_password,
            "password_hash": hash_password(raw_password),
            "failed_attempts": 0,
            "lockout_until": None,
            "is_blocked": False,
            "balance": 2500.00,
            "transaction_history": []
        }

    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8") as f:
            test_data = json.load(f)
    else:
        test_data = {
            "atm_cash": 5000.00,
            "users": {
                "user01": create_user_dict("Test@123"),
                "user02": create_user_dict("Test@456"),
                "user03": create_user_dict("Test@789")
            }
        }

    logged_user = login(test_data, save_data)

    if logged_user is not None:
        answer = input("Change password? (Y/N): ").strip().upper()
        if answer == "Y":
            change_password(test_data, logged_user, save_data)
    else:
        print("Login failed.")