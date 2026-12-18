"""
fluxIO systems — generator licencnih ključeva. NE distribuirati klijentima!
Upotreba:
  python tools/fluxio_keygen.py kupac@firma.rs                 → Pro, 365 dana
  python tools/fluxio_keygen.py kupac@firma.rs agency 730      → Agency, 2 godine
  python tools/fluxio_keygen.py ja@fluxiosystem.com developer 3650 → DEVELOPER nalog (pun pristup, generator licenci)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fluxio_license import fluxio_license_key, fluxio_license_parse  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    email = sys.argv[1]
    tier = sys.argv[2] if len(sys.argv) > 2 else "pro"
    days = int(sys.argv[3]) if len(sys.argv) > 3 else 365
    key = fluxio_license_key(email, tier, days)
    t, until = fluxio_license_parse(email, key)
    print(f"{email}\t{key}\t{t} do {until:%d.%m.%Y.}")
