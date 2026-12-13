"""
fluxIO systems — licenciranje (offline, ključ vezan za e-mail, nivo i datum isteka).
Ključ:  FXSEO-<N><YYMMDD>-XXXXX-XXXXX-XXXXX-XXXXX    N = nivo (P = Pro, A = Agency), YYMMDD = važi do
Potpis = HMAC-SHA256(tajna, "email|N|YYMMDD").  Bez ključa: 14 dana Pro probni period, zatim Besplatna verzija.
Napomena: offline provera se može zaobići; za ozbiljnu zaštitu kasnije dodajte online aktivaciju.
"""
import base64
import datetime
import hashlib
import hmac
import re

from fluxio_config import FLUXIO_LICENSE_SECRET, FLUXIO_TIER_CODES, FLUXIO_TIERS, FLUXIO_TRIAL_DAYS


def fluxio_license_sig(email, code, date6):
    msg = f"{email.strip().lower()}|{code}|{date6}".encode("utf-8")
    return base64.b32encode(hmac.new(FLUXIO_LICENSE_SECRET, msg, hashlib.sha256).digest()).decode()[:20]


def fluxio_license_key(email, tier="pro", days=365, until=None):
    code = {v: k for k, v in FLUXIO_TIER_CODES.items()}[tier]
    until = until or (datetime.date.today() + datetime.timedelta(days=days))
    d6 = until.strftime("%y%m%d")
    sig = fluxio_license_sig(email, code, d6)
    return f"FXSEO-{code}{d6}-" + "-".join(sig[i:i + 5] for i in range(0, 20, 5))


def fluxio_license_parse(email, key):
    """Vraća (nivo, datum_isteka) ili (None, poruka_greške)."""
    k = (key or "").strip().upper()
    m = re.match(r"^FXSEO-([A-Z])(\d{6})-([A-Z2-7]{5})-([A-Z2-7]{5})-([A-Z2-7]{5})-([A-Z2-7]{5})$", k)
    if not m or not email:
        return None, "Neispravan format ključa."
    code, d6 = m.group(1), m.group(2)
    if code not in FLUXIO_TIER_CODES:
        return None, "Nepoznat nivo licence."
    if not hmac.compare_digest(fluxio_license_sig(email, code, d6), "".join(m.groups()[2:])):
        return None, "Ključ ne odgovara e-mail adresi."
    until = datetime.datetime.strptime(d6, "%y%m%d").date()
    return FLUXIO_TIER_CODES[code], until


def fluxio_license_state(settings):
    email = settings.value("license/email", "", str)
    key = settings.value("license/key", "", str)
    today = datetime.date.today()
    start = settings.value("license/trial_start", "", str)
    if not start:
        start = today.isoformat()
        settings.setValue("license/trial_start", start)
    trial_left = FLUXIO_TRIAL_DAYS - (today - datetime.date.fromisoformat(start)).days
    tier, until = fluxio_license_parse(email, key) if key else (None, "")
    state = {"email": email, "key": key, "expires": None, "days_left": None, "expired": False, "message": ""}
    if tier and until >= today:
        state.update(tier=tier, licensed=True, expires=until, days_left=(until - today).days)
        label = f"{FLUXIO_TIERS[tier]['label']} · važi do {until:%d.%m.%Y.}"
    else:
        if tier and until < today:
            state.update(expired=True, message=f"Licenca je istekla {until:%d.%m.%Y.}")
        elif key:
            state["message"] = until or "Neispravan ključ."
        if trial_left > 0 and not state["expired"]:
            state.update(tier="trial", licensed=False, days_left=trial_left)
            label = f"Pro probni period · još {trial_left} {'dan' if trial_left == 1 else 'dana'}"
        else:
            state.update(tier="free", licensed=False)
            label = f"Besplatna verzija · do {FLUXIO_TIERS['free']['urls']} URL-ova"
    state["label"] = label
    state["limits"] = FLUXIO_TIERS[state["tier"]]
    state["limit"] = state["limits"]["urls"]       # kompatibilnost sa v1.x
    return state


def fluxio_license_save(settings, email, key):
    tier, until = fluxio_license_parse(email, key)
    if not tier:
        return False, until
    if until < datetime.date.today():
        return False, f"Ključ je istekao {until:%d.%m.%Y.}"
    settings.setValue("license/email", email.strip())
    settings.setValue("license/key", key.strip().upper())
    return True, f"{FLUXIO_TIERS[tier]['label']} licenca aktivirana — važi do {until:%d.%m.%Y.}"


def fluxio_license_remove(settings):
    settings.remove("license/email")
    settings.remove("license/key")


def fluxio_feature(settings, feature):
    """Vrednost ograničenja/funkcije za trenutni nivo (npr. 'offer', 'urls', 'projects')."""
    return fluxio_license_state(settings)["limits"].get(feature)
