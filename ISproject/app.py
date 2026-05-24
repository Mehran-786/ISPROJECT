"""
Algorithmic Trade-Sentinel -- Flask Application (Stable Logic + Logging)
Registration, Login with Account Lockout & reCAPTCHA, IDPS Monitoring,
Custom 2FA Security Key, and Personalized Dashboard.
"""

import sqlite3
import hashlib
import os
import time
import logging
from datetime import datetime, timedelta
# pyrefly: ignore [missing-import]
import requests as http_requests
# pyrefly: ignore [missing-import]
from flask import Flask, render_template, request, redirect, url_for, session, flash

# --- Logging Setup (IDPS) ---
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)

logging.basicConfig(
    filename="security.log",
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

app = Flask(__name__)
app.secret_key = "super_secret_sentinel_key_2026"

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "crypto_portal.db")
RECAPTCHA_SECRET = "6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe"


# --- Database and Crypto Helpers ---

def get_db():
    """Establish a secure connection to the SQLite database with WAL mode."""
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute('pragma journal_mode=wal')
    conn.row_factory = sqlite3.Row
    return conn

def sha256_hash(password: str) -> str:
    """Generate SHA-256 hash for secure string comparison."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def log_activity(username, activity_type, status, ip_address):
    """Log security and authentication events into the database logs table."""
    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO activity_logs (username, activity_type, status, ip_address) VALUES (?, ?, ?, ?)",
            (username, activity_type, status, ip_address)
        )
        conn.commit()
        conn.close()
    except Exception as e:
        logging.error("Failed to write to database log: %s", e)


# --- Authentication and Security Routes ---

@app.route("/")
def index():
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        security_key = request.form.get("security_key", "").strip()

        # --- reCAPTCHA Validation ---
        recaptcha_response = request.form.get("g-recaptcha-response", "")
        if not recaptcha_response:
            logging.warning(f"Bot attempt blocked for user: '{username}' (Missing CAPTCHA).")
            flash("Please verify CAPTCHA.", "error")
            return render_template("login.html")

        try:
            captcha_result = http_requests.post(
                "https://www.google.com/recaptcha/api/siteverify",
                data={"secret": RECAPTCHA_SECRET, "response": recaptcha_response},
                timeout=10,
            ).json()
            if not captcha_result.get("success"):
                logging.warning(f"Bot attempt blocked for user: '{username}' (CAPTCHA Failed).")
                log_activity(username, "Detection Event", "CAPTCHA Failed", request.remote_addr)
                flash("CAPTCHA verification failed. Bots are not allowed.", "error")
                return render_template("login.html")
        except Exception as e:
            logging.error(f"CAPTCHA Verification System Error: {e}")
            flash("Security service is temporarily unavailable. Please try again.", "error")
            return render_template("login.html")

        conn = get_db()
        user_row = conn.execute(
            "SELECT * FROM trader_accounts WHERE username = ?", (username,)
        ).fetchone()

        # --- Account Lockout / Cooldown Verification ---
        if user_row:
            locked_until = user_row["locked_until"]
            if locked_until is not None:
                try:
                    lock_time = datetime.strptime(locked_until, "%Y-%m-%d %H:%M:%S")
                    if lock_time > datetime.now():
                        conn.close()
                        logging.warning(f"Login Rejected: Account '{username}' is in cooldown state.")
                        log_activity(username, "Login Attempt", "Blocked (Account Locked)", request.remote_addr)
                        flash("Account is temporarily locked. Please try again later.", "error")
                        return render_template("login.html")
                    else:
                        # Cooldown period expired, resetting thresholds
                        conn.execute(
                            "UPDATE trader_accounts SET failed_attempts = 0, locked_until = NULL WHERE username = ?",
                            (username,),
                        )
                        conn.commit()
                        user_row = conn.execute(
                            "SELECT * FROM trader_accounts WHERE username = ?", (username,)
                        ).fetchone()
                except Exception as ex:
                    logging.error(f"Error evaluating lock time: {ex}")

        # --- Password & Static 2FA Key Validation ---
        is_authenticated = (
            user_row and 
            user_row["password_hash"] == sha256_hash(password) and 
            user_row["security_key"] == sha256_hash(security_key)
        )

        if is_authenticated:
            # Login successful, clear rolling windows and counter values
            conn.execute(
                "UPDATE trader_accounts SET failed_attempts = 0, locked_until = NULL WHERE username = ?",
                (username,),
            )
            conn.commit()
            conn.close()

            session.pop("failed_timestamps", None)
            logging.info(f"Successful login for user: {username}")
            log_activity(username, "Login", "Success", request.remote_addr)
            
            session["username"] = user_row["username"]
            return redirect(url_for("dashboard"))
        else:
            # Authentication failed processing
            log_activity(username, "Login Attempt", "Failed (Invalid Credentials/Key)", request.remote_addr)
            logging.warning(f"Failed login attempt for username: {username}")

            # --- Intrusion Detection System (Rolling Window Tracking) ---
            if "failed_timestamps" not in session:
                session["failed_timestamps"] = []
            
            failed_ts = session["failed_timestamps"]
            failed_ts.append(time.time())
            now = time.time()
            # Retain only failed timestamps within the last 30 seconds
            failed_ts = [t for t in failed_ts if now - t <= 30]
            session["failed_timestamps"] = failed_ts

            # Allow exactly 5 failures before locking on the 6th attempt
            if len(failed_ts) > 5:
                # Triggering immediate 2-minute cooldown via IDPS threshold break
                logging.critical(f"DETECTION EVENT: High-speed brute-force attack detected for '{username}'.")
                log_activity(username, "Detection Event", "Brute-force Blocked (IDPS)", request.remote_addr)
                
                lock_time = (datetime.now() + timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S")
                if user_row:
                    conn.execute("UPDATE trader_accounts SET locked_until = ? WHERE username = ?", (lock_time, username))
                    conn.commit()
                conn.close()
                session["failed_timestamps"] = []
                flash("Suspicious activity detected. Account locked for 2 minutes.", "error")
                return render_template("login.html")
            else:
                if user_row:
                    new_count = user_row["failed_attempts"] + 1
                    locked = None
                    
                    # Allow exactly 5 complete failures before the cooldown
                    if new_count > 5:
                        # Triggering a 5-minute consecutive failure cooldown
                        locked = (datetime.now() + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
                        logging.critical(f"Intrusion Alert: Account '{username}' locked due to exceeding 5 consecutive failures.")
                        log_activity(username, "Detection Event", "Account Locked (Consecutive Failures)", request.remote_addr)
                        flash("Account locked! Too many failed attempts. Try again after 5 minutes.", "error")
                    else:
                        # Will show this message exactly 5 times before locking
                        flash("Invalid credentials or Security Key.", "error")
                    
                    conn.execute("UPDATE trader_accounts SET failed_attempts = ?, locked_until = ? WHERE username = ?", (new_count, locked, username))
                    conn.commit()
                    conn.close()
                else:
                    conn.close()
                    flash("Invalid credentials or Security Key.", "error")
                return render_template("login.html")

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        security_key = request.form.get("security_key", "").strip()

        recaptcha_response = request.form.get("g-recaptcha-response", "")
        if not recaptcha_response:
            flash("Please verify CAPTCHA to register.", "error")
            return render_template("register.html")
            
        try:
            captcha_result = http_requests.post(
                "https://www.google.com/recaptcha/api/siteverify",
                data={"secret": RECAPTCHA_SECRET, "response": recaptcha_response},
                timeout=10,
            ).json()
            if not captcha_result.get("success"):
                flash("CAPTCHA verification failed.", "error")
                return render_template("register.html")
        except Exception as e:
            logging.error(f"CAPTCHA Registration Check Failure: {e}")
            flash("Security service is temporarily unavailable. Please try again.", "error")
            return render_template("register.html")

        if not username or not password or not security_key:
            flash("All fields are required.", "error")
            return render_template("register.html")

        conn = get_db()
        existing = conn.execute("SELECT id FROM trader_accounts WHERE username = ?", (username,)).fetchone()

        if existing:
            flash("Username already taken.", "error")
            conn.close()
            return render_template("register.html")

        conn.execute(
            "INSERT INTO trader_accounts (username, password_hash, security_key) VALUES (?, ?, ?)",
            (username, sha256_hash(password), sha256_hash(security_key)),
        )
        conn.commit()
        conn.close()

        logging.info(f"New user database record generated for: {username}")
        log_activity(username, "Registration", "Success", request.remote_addr)

        session["username"] = username
        return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/dashboard")
def dashboard():
    if "username" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))
    
    username = session["username"]
    conn = get_db()
    
    # Locate the second most recent success log to mark the boundaries of the previous session
    last_success = conn.execute(
        "SELECT timestamp FROM activity_logs WHERE username = ? AND activity_type = 'Login' AND status = 'Success' ORDER BY id DESC LIMIT 1 OFFSET 1",
        (username,)
    ).fetchone()
    
    security_alert = None
    
    if last_success:
        last_time = last_success["timestamp"]
        # Fetch the latest critical lockout/cooldown trigger that occurred after the last safe session
        latest_attack = conn.execute(
            "SELECT timestamp FROM activity_logs WHERE username = ? AND timestamp > ? AND activity_type = 'Detection Event' ORDER BY id DESC LIMIT 1",
            (username, last_time)
        ).fetchone()
    else:
        # Initial login query context for scanning historical detection records
        latest_attack = conn.execute(
            "SELECT timestamp FROM activity_logs WHERE username = ? AND activity_type = 'Detection Event' ORDER BY id DESC LIMIT 1",
            (username,)
        ).fetchone()
        
    if latest_attack:
        # Extract precise database execution timestamp for notification UI injection
        attack_time = latest_attack["timestamp"]
        # Yahan text ko English mein update kiya gaya hai:
        security_alert = f"Multiple failed login attempts were detected on your account, which triggered a temporary security lockout. This event was recorded on {attack_time}."
            
    conn.close()
    return render_template("dashboard.html", username=username, security_alert=security_alert)


@app.route("/logout")
def logout():
    if "username" in session:
        log_activity(session["username"], "Logout", "Success", request.remote_addr)
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000, threaded=True)