"""
fluxIO systems — NALOZI korisnika (lokalno, bez GUI-ja). Licenca je vezana za nalog.

Uloge:
  developer  — pun pristup: sve funkcije bez ograničenja + generator licenci + upravljanje nalozima.
               Dobija se isključivo DEVELOPERSKIM licencnim ključem (nivo „D“, tools/fluxio_keygen.py … developer),
               tako da je kupac ne može sam sebi dodeliti.
  admin      — vlasnik instalacije (prvi nalog): upravlja nalozima na ovom računaru.
  user       — korisnik: radi u aplikaciji sa licencom svog naloga.

Čuvanje: <AppData>/fluxIO systems/TechnicalSEOChecker/fluxio_accounts.json (lozinke: PBKDF2-SHA256, 200.000 iteracija, so).
Svaki nalog ima i polja za buduću web sinhronizaciju (server_id, sync) — kada se poveže web servis za naloge i
licence (FLUXIO_ACCOUNT_API_URL), lokalni nalog se samo poveže sa serverskim (isti e-mail), bez promene strukture.
Napomena: lokalni nalozi štite od slučajnog korišćenja tuđeg naloga na istom računaru; pravu zaštitu daje web prijava.
"""
import datetime
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid

FLUXIO_ROLES = {"developer": "Developer", "admin": "Administrator", "user": "Korisnik"}
FLUXIO_PBKDF2_ITER = 200_000


def fluxio_accounts_path():
    from PyQt6.QtCore import QStandardPaths
    folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "fluxio_accounts.json")


def fluxio_accounts_load(path=None):
    path = path or fluxio_accounts_path()
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("accounts"), list):
            return data
    except (OSError, ValueError):
        pass
    return {"version": 1, "accounts": []}


def fluxio_accounts_save(data, path=None):
    path = path or fluxio_accounts_path()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)                     # atomično — nema polovično upisanog fajla


def fluxio_hash(password, salt=None, iterations=FLUXIO_PBKDF2_ITER):
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations)
    return f"pbkdf2${iterations}${salt}${dk.hex()}"


def fluxio_check_password(password, stored):
    try:
        _, it, salt, _h = stored.split("$")
        return hmac.compare_digest(fluxio_hash(password, salt, int(it)), stored)
    except (ValueError, AttributeError):
        return False


def fluxio_password_problem(password):
    if len(password) < 8:
        return "Lozinka mora imati najmanje 8 znakova."
    if password.isdigit() or password.isalpha():
        return "Lozinka treba da sadrži i slova i brojeve."
    return ""


def fluxio_find(data, email=None, acc_id=None):
    for a in data["accounts"]:
        if (email and a["email"].lower() == email.strip().lower()) or (acc_id and a["id"] == acc_id):
            return a
    return None


def fluxio_account_create(data, name, email, password, role="user", license_key=""):
    if fluxio_find(data, email):
        raise ValueError("Nalog sa ovom e-mail adresom već postoji.")
    acc = {"id": str(uuid.uuid4()), "name": name.strip(), "email": email.strip().lower(), "role": role,
           "password": fluxio_hash(password), "license_key": license_key.strip().upper(),
           "created": datetime.datetime.now().isoformat(timespec="seconds"), "last_login": None,
           "server_id": None, "sync": {"updated": time.time(), "pending": True}}
    data["accounts"].append(acc)
    return acc


def fluxio_effective_role(acc):
    """Developer uloga postoji samo uz važeći developerski ključ vezan za e-mail naloga."""
    if not acc:
        return None
    from fluxio_license import fluxio_license_parse
    if acc.get("license_key"):
        tier, until = fluxio_license_parse(acc.get("license_email") or acc["email"], acc["license_key"])
        if tier == "developer" and until >= datetime.date.today():
            return "developer"
    return acc.get("role", "user") if acc.get("role") in ("admin", "user") else "user"


def fluxio_can(acc, action):
    """Prava: manage_accounts (admin, developer), keygen (developer), all_features (developer)."""
    role = fluxio_effective_role(acc)
    return {"manage_accounts": role in ("admin", "developer"), "keygen": role == "developer",
            "all_features": role == "developer"}.get(action, False)


def fluxio_apply_license(settings, acc):
    """Licenca naloga → podešavanja koja čita fluxio_license (ostatak aplikacije ostaje isti)."""
    if acc and acc.get("license_key"):
        settings.setValue("license/email", acc.get("license_email") or acc["email"])
        settings.setValue("license/key", acc["license_key"])
    else:
        settings.remove("license/email")
        settings.remove("license/key")


def fluxio_account_set_license(email, key):
    """Prozor „Licenca“ → licenca se upisuje u prijavljeni nalog (prati korisnika, ne računar)."""
    from fluxio_shared import fx
    acc = fx.get("account")
    if not acc:
        return
    data = fluxio_accounts_load()
    a = fluxio_find(data, acc_id=acc["id"])
    if not a:
        return
    a["license_key"] = (key or "").strip().upper()
    a["license_email"] = (email or "").strip().lower() if key else ""
    a["sync"] = {"updated": time.time(), "pending": True}
    fluxio_accounts_save(data)
    fx["account"] = a
