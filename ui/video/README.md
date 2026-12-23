# Video uputstva

Video fajlovi u ovom folderu se puštaju u aplikaciji, u prozoru „Uputstvo“ (jezičak **Video**). Rade i bez interneta i
ulaze u .exe (`pyinstaller --add-data "ui;ui"`).

| Fajl | Uputstvo | Gde se otvara |
|---|---|---|
| `pagespeed-api-kljuc.mp4` | Kako se podešava Google PageSpeed API ključ | Brzina i monitoring → PageSpeed → **Uputstvo** |

- Format: **MP4 (H.264 video + AAC zvuk)**, 1280×720 ili 1920×1080. Preporučeno do ~3 min i do ~30 MB.
- Ime i putanja se podešavaju u `fluxio_config.py` → `FLUXIO_GUIDE_VIDEOS`.
- Umesto lokalnog fajla može se upisati link (`"url"`, npr. YouTube). Lokalni fajl ima prednost.
- Dok nijedno nije podešeno, jezičak prikazuje „Video uputstvo uskoro“.

Predlog scenarija za PageSpeed video (prati tekst u `dialogs/fluxio_help_content.py` → `FLUXIO_PSI_KEY_GUIDE`):
1. console.cloud.google.com → prijava.
2. New project → „fluxIO PageSpeed“ → Create.
3. APIs & Services → Library → „PageSpeed Insights API“ → Enable.
4. Credentials → Create credentials → API key → kopiranje.
5. Edit API key → API restrictions → samo PageSpeed Insights API → Save.
6. fluxIO → Brzina i monitoring → PageSpeed → nalepiti ključ → Proveri ključ → Pokreni PageSpeed.
