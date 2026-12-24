"""Authentification : mots de passe hachés (PBKDF2-SHA256) et rôles. Sans dépendance à Streamlit."""
import hashlib
import hmac
import secrets
from datetime import datetime, timezone

ITERATIONS = 600_000
ROLES = ("admin", "viewer")
# Faux hash, utilisé quand l'identifiant n'existe pas : le temps de réponse reste identique.
_DUMMY = f"pbkdf2_sha256${ITERATIONS}${'00' * 16}${'00' * 32}"


def hash_password(password, iterations=ITERATIONS):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), iterations).hex()
    return f"pbkdf2_sha256${iterations}${salt}${digest}"


def verify_password(password, stored):
    try:
        algo, iterations, salt, digest = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        test = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations)).hex()
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(test, digest)


def create_user(db, username, password, role, full_name=""):
    """Crée un compte. Lève ValueError si les données sont invalides, DuplicateKeyError si le compte existe."""
    username = username.strip().lower()
    if not username:
        raise ValueError("L'identifiant est vide.")
    if role not in ROLES:
        raise ValueError(f"Rôle inconnu : {role} (attendu : {', '.join(ROLES)}).")
    if len(password) < 8:
        raise ValueError("Le mot de passe doit contenir au moins 8 caractères.")
    db.users.create_index("username", unique=True)
    db.users.insert_one({"username": username, "password_hash": hash_password(password),
                         "role": role, "full_name": full_name.strip(),
                         "created_at": datetime.now(timezone.utc)})


def authenticate(db, username, password):
    """Retourne {username, role, full_name} si les identifiants sont corrects, sinon None."""
    user = db.users.find_one({"username": username.strip().lower()})
    ok = verify_password(password, user["password_hash"] if user else _DUMMY)
    if not (user and ok):
        return None
    db.users.update_one({"_id": user["_id"]}, {"$set": {"last_login": datetime.now(timezone.utc)}})
    return {"username": user["username"], "role": user["role"], "full_name": user.get("full_name", "")}