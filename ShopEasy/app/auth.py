"""Phase 11 – accounts, passwords and role-based access control (data/auth.db).

Usage: python -m app.auth --seed

WHY a separate file: `python -m app.db` and the evaluation wipe shop.db, but
accounts and conversation ownership must survive that.
"""
import argparse
import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone

from app import audit, db
from app.config import DATA_DIR

AUTH_DB_PATH = DATA_DIR / "auth.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY,
    email         TEXT UNIQUE,
    name          TEXT,
    password_hash TEXT,
    role          TEXT CHECK (role IN ('customer', 'manager')),
    customer_id   TEXT NULL,
    created_at    TEXT
);
-- Every conversation belongs to exactly one customer (thread_id is the key).
CREATE TABLE IF NOT EXISTS chat_threads (
    thread_id   TEXT PRIMARY KEY,
    customer_id TEXT,
    title       TEXT,
    created_at  TEXT
);
"""

PBKDF2_ITERATIONS = 200_000
MIN_PASSWORD_LENGTH = 8
MAX_NAME_LENGTH = 60
MAX_EMAIL_LENGTH = 254
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 60

# One message for every failure, so nobody can discover which emails exist.
LOGIN_ERROR = "Invalid email or password."

CUSTOMER_PASSWORD = "Customer@123"  # demo accounts for class only
MANAGER_PASSWORD = "Manager@123"

# (email, name, role, customer_id)
SEED_ACCOUNTS = [
    ("asha@shopeasy.test", "Asha", "customer", "C001"),
    ("ravi@shopeasy.test", "Ravi", "customer", "C002"),
    ("priya.manager@shopeasy.test", "Priya", "manager", None),
    ("arjun.manager@shopeasy.test", "Arjun", "manager", None),
    ("meera.manager@shopeasy.test", "Meera", "manager", None),
]

# (order id suffix, item, amount, status, days since delivery or None)
DEMO_ORDERS = [
    ("01", "Wireless mouse", 650, "DELIVERED", 1),    # auto refund
    ("02", "Smart watch", 2400, "DELIVERED", 2),      # manager approval
    ("03", "Laptop stand", 899, "SHIPPED", None),     # not eligible
]

_EMAIL_FORMAT = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_setup_lock = threading.Lock()


def get_auth_connection() -> sqlite3.Connection:
    """Open auth.db, creating the tables on first use."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(AUTH_DB_PATH)
    conn.row_factory = sqlite3.Row
    # WHY WAL: lets one user read while another writes.
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    return conn


def _now() -> str:
    """Current UTC time as ISO 8601."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize_email(email: str) -> str:
    """Trim and lower-case, so ' Asha@ShopEasy.test ' finds the same account."""
    return (email or "").strip().lower()


# --- Passwords ------------------------------------------------------------

def hash_password(password: str, salt: bytes | None = None,
                  iterations: int = PBKDF2_ITERATIONS) -> str:
    """Return 'iterations$salt$hash'. The plain password is never stored.

    WHY a random salt per user: two people with the same password get different
    hashes. WHY many iterations: it makes guessing passwords slow.
    """
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"{iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Hash the attempt with the stored salt and compare.

    WHY compare_digest: it takes the same time wherever the strings differ.
    """
    iterations, salt_hex, _ = stored.split("$")
    return hmac.compare_digest(hash_password(password, bytes.fromhex(salt_hex), int(iterations)), stored)


# Checked when the email is unknown, so both kinds of failure take equally long.
_DUMMY_HASH = hash_password(secrets.token_hex(16))


# --- Users and roles ------------------------------------------------------

def get_user(email: str) -> dict | None:
    """Return the user record for this email, without the password hash."""
    conn = get_auth_connection()
    try:
        row = conn.execute(
            "SELECT user_id, email, name, role, customer_id, created_at FROM users WHERE email = ?",
            (normalize_email(email),),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def deny(user: dict | None, reason: str) -> None:
    """Write an ACCESS_DENIED audit row, then raise PermissionError.

    WHY one place: no refusal can ever be raised without leaving a trace.
    """
    actor = (user or {}).get("email") or "anonymous"
    audit.log(actor, "ACCESS_DENIED", None, reason)
    raise PermissionError("Access denied.")


def require_role(user: dict | None, role: str) -> dict:
    """The RBAC check. Return the user's record from auth.db, or deny.

    WHY this is called inside every protected function: hiding a button only
    changes what is drawn; the function behind it could still be called.
    WHY re-read the database: the role and customer_id we act on come from our
    own records, so an edited or stale session dict cannot grant anything.
    Callers must use the RETURNED record.
    """
    record = get_user(user.get("email", "")) if user else None
    if record is None or record["user_id"] != user.get("user_id") or record["role"] != role:
        deny(user, f"required role: {role}; actual role: {record['role'] if record else 'none'}")
    return record


# --- Seeding and first-start setup ----------------------------------------

def _insert_user(conn: sqlite3.Connection, email: str, name: str, password: str,
                 role: str, customer_id: str | None) -> None:
    """Insert one account with a hashed password (caller commits)."""
    conn.execute(
        "INSERT INTO users (email, name, password_hash, role, customer_id, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (email, name, hash_password(password), role, customer_id, _now()),
    )


def seed_accounts() -> int:
    """Create any missing demo account; return how many were added.

    WHY check first: running this on every app start must add no duplicates.
    """
    conn = get_auth_connection()
    try:
        added = 0
        with conn:
            conn.execute("BEGIN IMMEDIATE")  # one writer at a time
            for email, name, role, customer_id in SEED_ACCOUNTS:
                if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
                    continue
                password = MANAGER_PASSWORD if role == "manager" else CUSTOMER_PASSWORD
                _insert_user(conn, email, name, password, role, customer_id)
                added += 1
        return added
    finally:
        conn.close()


def first_start_setup() -> int:
    """Create shop.db only if it is missing, then seed accounts. Deletes nothing.

    WHY the exists() check: init_db() wipes shop.db, so it may only run when
    there is nothing to lose. The lock stops two browser tabs doing it at once.
    """
    with _setup_lock:
        if not db.DB_PATH.exists():
            db.init_db()
        return seed_accounts()


# --- Customer data in shop.db ---------------------------------------------

def ensure_customer_data(user: dict) -> None:
    """Make sure this customer has a shop.db row and some orders.

    WHY on every login: shop.db can be reset while auth.db keeps the account.
    """
    me = require_role(user, "customer")  # RBAC: writes only the caller's own rows
    customer_id = me["customer_id"]
    conn = db.get_connection()
    try:
        with conn:
            conn.execute("BEGIN IMMEDIATE")  # two logins at once must not both insert
            if not conn.execute("SELECT 1 FROM customers WHERE customer_id = ?",
                                (customer_id,)).fetchone():
                conn.execute("INSERT INTO customers (customer_id, name, email) VALUES (?, ?, ?)",
                             (customer_id, me["name"], me["email"]))
            if conn.execute("SELECT 1 FROM orders WHERE customer_id = ?", (customer_id,)).fetchone():
                return
            rows = [o for o in db.ORDERS if o[1] == customer_id]  # C001 / C002 seed rows
            if not rows:  # a registered customer: C003 gets orders 301, 302, 303
                prefix = str(int(customer_id[1:]))  # digits only: the router extracts digits
                rows = [(prefix + suffix, customer_id, item, amount, status, days)
                        for suffix, item, amount, status, days in DEMO_ORDERS]
            conn.executemany(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
                [(oid, cid, item, amount, status, db.days_ago(days) if days is not None else None)
                 for oid, cid, item, amount, status, days in rows],
            )
    finally:
        conn.close()


def _next_customer_id(auth_conn: sqlite3.Connection) -> str:
    """The next free C-number.

    WHY look in both databases: reusing an id would hand a new person someone
    else's orders and refunds.
    """
    shop = db.get_connection()
    try:
        used = shop.execute("SELECT customer_id FROM customers").fetchall()
    finally:
        shop.close()
    used += auth_conn.execute("SELECT customer_id FROM users WHERE customer_id IS NOT NULL").fetchall()
    return f"C{max((int(row[0][1:]) for row in used), default=0) + 1:03d}"


# --- Register, log in, log out --------------------------------------------

def register(name: str, email: str, password: str, confirm: str) -> dict:
    """Create a CUSTOMER account. Raises ValueError with a message for the user.

    WHY there is no role argument: nothing a visitor sends can make a manager.
    """
    name, email = " ".join((name or "").split()), normalize_email(email)
    if not name or len(name) > MAX_NAME_LENGTH:
        raise ValueError(f"Please enter your name (up to {MAX_NAME_LENGTH} characters).")
    if len(email) > MAX_EMAIL_LENGTH or not _EMAIL_FORMAT.fullmatch(email):
        raise ValueError("Please enter a valid email address.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if password != confirm:
        raise ValueError("Passwords do not match.")

    conn = get_auth_connection()
    try:
        with conn:
            conn.execute("BEGIN IMMEDIATE")  # so two sign-ups cannot get the same C-number
            if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
                raise ValueError("That email is already registered.")
            _insert_user(conn, email, name, password, "customer", _next_customer_id(conn))
    finally:
        conn.close()

    user = get_user(email)
    ensure_customer_data(user)
    audit.log(email, "REGISTER", None, f"customer_id={user['customer_id']}")
    return user


def authenticate(email: str, password: str) -> dict | None:
    """Return the user record if the password is right, else None. Audits both."""
    email = normalize_email(email)[:MAX_EMAIL_LENGTH]
    conn = get_auth_connection()
    try:
        row = conn.execute("SELECT password_hash FROM users WHERE email = ?", (email,)).fetchone()
    finally:
        conn.close()

    ok = verify_password(password, row["password_hash"] if row else _DUMMY_HASH)
    if not (row and ok):
        audit.log(email, "LOGIN_FAILED", None, f"email={email}")  # never the password
        return None

    user = get_user(email)
    if user["role"] == "customer":
        ensure_customer_data(user)
    audit.log(email, "LOGIN_SUCCESS", None, f"role={user['role']}")
    return user


def login(email: str, password: str, attempts: dict) -> tuple[dict | None, str]:
    """Authenticate with a lockout. Return (user, "") or (None, error message).

    `attempts` is a dict the UI keeps for one browser session. After
    MAX_LOGIN_ATTEMPTS failures, even a correct password waits LOCKOUT_SECONDS.
    """
    wait = attempts.get("locked_until", 0) - time.time()
    if wait > 0:
        return None, f"Too many failed attempts. Try again in {int(wait) + 1} seconds."

    user = authenticate(email, password)
    if user:
        attempts.clear()
        return user, ""

    attempts["failed"] = attempts.get("failed", 0) + 1
    if attempts["failed"] >= MAX_LOGIN_ATTEMPTS:
        attempts.update(failed=0, locked_until=time.time() + LOCKOUT_SECONDS)
    return None, LOGIN_ERROR


def logout(user: dict) -> None:
    """Record the logout; the UI then clears its session."""
    audit.log(user["email"], "LOGOUT", None, f"role={user['role']}")


# --- Chat threads ---------------------------------------------------------

def create_thread(user: dict) -> str:
    """Start a conversation owned by the logged-in customer; return its id."""
    me = require_role(user, "customer")  # RBAC: only customers have conversations
    thread_id = str(uuid.uuid4())
    conn = get_auth_connection()
    try:
        with conn:
            count = conn.execute("SELECT COUNT(*) FROM chat_threads WHERE customer_id = ?",
                                 (me["customer_id"],)).fetchone()[0]
            conn.execute("INSERT INTO chat_threads VALUES (?, ?, ?, ?)",
                         (thread_id, me["customer_id"], f"Conversation {count + 1}", _now()))
    finally:
        conn.close()
    return thread_id


def list_threads(user: dict) -> list[dict]:
    """The logged-in customer's conversations, newest first."""
    me = require_role(user, "customer")  # RBAC: filtered by the record's customer_id
    conn = get_auth_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM chat_threads WHERE customer_id = ? ORDER BY rowid DESC",
            (me["customer_id"],),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def require_thread_owner(user: dict, thread_id: str) -> dict:
    """Return the customer's record if the thread is theirs, else deny.

    WHY: a thread_id is just a string. Knowing one must not be enough to read
    or continue someone else's conversation. Unknown ids are denied too.
    """
    me = require_role(user, "customer")
    conn = get_auth_connection()
    try:
        owned = conn.execute(
            "SELECT 1 FROM chat_threads WHERE thread_id = ? AND customer_id = ?",
            (thread_id, me["customer_id"]),
        ).fetchone()
    finally:
        conn.close()
    if not owned:
        deny(me, f"thread not owned by {me['customer_id']}: {str(thread_id)[:64]}")
    return me


def customer_emails() -> dict[str, str]:
    """Map customer_id -> login email (used by the manager's approval cards)."""
    conn = get_auth_connection()
    try:
        rows = conn.execute("SELECT customer_id, email FROM users WHERE role = 'customer'").fetchall()
        return {r["customer_id"]: r["email"] for r in rows}
    finally:
        conn.close()


def main() -> None:
    """`python -m app.auth --seed`: create missing demo accounts."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", action="store_true", help="create the demo accounts")
    if not parser.parse_args().seed:
        parser.print_help()
        return
    added = first_start_setup()
    conn = get_auth_connection()
    try:
        rows = conn.execute("SELECT email, role, customer_id FROM users ORDER BY user_id").fetchall()
    finally:
        conn.close()
    for r in rows:
        print(f"  {r['email']:<30} {r['role']:<9} {r['customer_id'] or '-'}")
    print(f"Added {added} account(s); {len(rows)} total.")


if __name__ == "__main__":
    main()
