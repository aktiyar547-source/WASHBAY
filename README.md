# MECRC Wash Bay Training — offline Android app

Version 1.1.0 (1 Dec 2026). Package `com.mecrc.washbaytraining`.

One self-contained HTML page (`app/src/main/assets/index.html`, about 2.4 MB) runs inside a small Android WebView app.
The app has **no INTERNET permission**, and the page blocks every network request (Content-Security-Policy `connect-src 'none'`).
All records are stored on the phone only.

## What is inside

| Part | Where |
|---|---|
| Android wrapper (Java, WebView, file share, print, back button, 5-minute away sign-out) | `app/` |
| GitHub Actions build (on a `v*` tag) | `.github/workflows/build-apk.yml` |
| App code and screen text in 7 languages | `web/src/` (`app.js`, `shell.html`, `strings_<lang>.json`) |
| Training content extracted from the decks | `web/work/data/modules_en.json`, photos in `web/work/data/img/` |
| Translated modules (machine translation, needs native review) | `web/packs/<lang>/<module>.json` |
| Voice-over files (none yet) | `web/audio/<lang>/<module>-<lesson>.mp3` |
| Build, extract, translate and test scripts | `web/tools/` |
| Content changes, open points, test report, recording script | `docs/` |

## Build the APK

1. Push this folder to a GitHub repository.
2. **Signing (do this once, before the first real release).** Without it, GitHub signs with a temporary key that changes on
   every build, and phones then refuse to install an update over the old version (they must uninstall first, which deletes the
   training records). On a PC with Java:
   `keytool -genkeypair -v -keystore mecrc.jks -alias mecrc -keyalg RSA -keysize 2048 -validity 10000`
   Then in GitHub › Settings › Secrets › Actions add `KEYSTORE_BASE64` (the file as base64), `KEYSTORE_PASSWORD`, `KEY_ALIAS` (`mecrc`), `KEY_PASSWORD`.
   Keep `mecrc.jks` and its passwords safe: losing them means no future updates can be installed over this app.
3. Create a tag, for example `git tag v1.0.0 && git push origin v1.0.0`. The workflow rebuilds the page from `web/`, builds
   `MECRC-WashBay-v1.0.0.apk`, checks that it has no INTERNET permission, and attaches it to the GitHub release.

To rebuild only the page on a PC: `python3 web/tools/build.py web` (Python 3, standard library only) → `web/dist/index.html`.

## Install and first setup (each phone)

1. Copy the APK to the phone and open it. Allow "install unknown apps" for the file manager when Android asks.
2. Open the app. **First-time setup** asks for the admin password for *this phone*. The admin (Akhtiyar Khan, ID `ADMIN`) types it.
   There is no password recovery. If the admin password is forgotten, the only ways back are restoring a backup or clearing the app data (which deletes everything).
3. Sign in as `ADMIN` › open a person › **Issue temporary password**. Write it down and give it to the person.
   The person signs in and must choose their own password at once.
4. The 10 staff in the brief are pre-loaded. Add the other 5 with **Add person** (ID: letters and numbers only).

Shared phone or tablet: do steps 2–4 once; everyone signs in on the same device.
Personal phones: do steps 2–3 on each phone, issuing only that person's password.

## Rules built in

- 5 wrong passwords → that ID is locked for 15 minutes. Passwords are stored as salted PBKDF2-SHA256 hashes (120,000 rounds), never as text.
- The app signs the user out if it was in the background for 5 minutes or more.
- Quiz opens only after every lesson in the module has been read. Pass mark: 7 of 8 (M modules), 8 of 9 for 9-question IICL modules.
- Quiz attempts per module: 3 by default (admin › Settings; 0 = no limit). The admin can reset a person's attempts.
- Practical tasks are signed off by the admin/supervisor on the person's detail page (mirrors form F12).
- Certificate unlocks when all 27 modules are passed; print or save as PDF through the Android print dialog.

## Moving records between phones (no internet)

The admin's phone does **not** see what happens on other phones until a report file is imported.

1. Staff phone: Home › **Send my progress** › *Save / share file*. Android saves a copy in `Downloads/MECRC WashBay/` and opens the
   share sheet: choose Bluetooth, Nearby Share, WhatsApp, e-mail or USB.
2. Admin phone: Dashboard › **Import staff reports** › choose one or more files (or paste the text) › Import.
3. Each report carries the employee ID, phone ID, time and a SHA-256 checksum. The app refuses damaged or edited files,
   skips a file it has already imported, and skips a report older than one already imported from the same phone.
   Progress is merged: lessons read and attempts are combined, the best score and the earliest pass date are kept.

## Backup and restore

Admin › **Backup / Restore** › *Save / share file* saves everything on the phone (people, password hashes, progress) in one file.
Keep it private. *Restore* replaces everything on the phone with the backup. Backups are not encrypted.

## Reports

Admin › **Reports** (overall, pending/overdue, individual) › *Print / save as PDF*. **Export Excel** writes an `.xlsx` with a Summary sheet and a By-module sheet.

## Voice-over

The player plays `audio/<lang>/<module>-<lesson index from 0>.mp3` when the file exists (for example `audio/hi/M4-0.mp3`).
No recordings exist yet; every lesson says so. `docs/audio_recording_script.csv` lists every file name with the exact text to read.
Put the MP3 files in `web/audio/<lang>/` and build again; Admin › Content status shows how many files each module has.

## Known limits (honest list)

- Local sign-in is not tamper-proof. Anyone with the phone and developer tools (USB debugging, root) can read or change the stored
  records. Checksums detect accidental damage and casual edits of report files; they do not stop a determined person, because the
  method is inside the app.
- Clearing the app data, uninstalling, or installing an APK signed with a different key deletes all records on that phone. Make backups.
- There is no live dashboard across phones; the admin sees other phones only after importing their reports.
- Fonts come from the phone (Android includes Noto fonts for Devanagari, Bengali, Sinhala and Arabic). Check Sinhala and Bengali on the actual phones.
