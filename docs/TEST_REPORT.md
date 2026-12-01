# Test report — v1.1.0 (1 Dec 2026)

Run in headless Google Chrome (Linux, 400×860 portrait) against `web/dist/index.html`, the same file that goes into the APK.
Scripts: `web/tools/test_app.py`, `test_edges.py`, `test_viewer_dl.py`; translation checks `tr_apply.py`; leftover-English scan `scan_english.py`.

**Main suite 39/39, edge cases 11/11, trial-page save 1/1 passed.**

| Result | Test | Detail |
|---|---|---|
| PASS | first run shows setup |  |
| PASS | setup rejects short password |  |
| PASS | setup rejects mismatch |  |
| PASS | admin password stored hashed, not plain | pbkdf2 |
| PASS | 10 seeded staff |  |
| PASS | staff without issued password blocked |  |
| PASS | admin reaches dashboard |  |
| PASS | temporary password issued | Temporary password for MECRC478: NUNB5FJ4. Write it down now |
| PASS | lock after 5 wrong tries | Too many wrong tries. Try again in 15 minutes. |
| PASS | correct password refused while locked |  |
| PASS | forced password change on first sign-in |  |
| PASS | cannot reuse temp password |  |
| PASS | staff home after change |  |
| PASS | staff blocked from admin action (forged button) |  |
| PASS | quiz locked before lessons read |  |
| PASS | resume shows last lesson | Continue: M1, lesson 5 |
| PASS | quiz opens after last lesson |  |
| PASS | all-wrong quiz scores 0 and fails |  |
| PASS | all-correct quiz scores 8 and passes |  |
| PASS | staff progress file saved | WashBay_MECRC478_20261201-0713.wbr.json |
| PASS | no sign-out after 4 min away |  |
| PASS | auto sign-out after 5 min away |  |
| PASS | admin imports staff report | MECRC478 (Khalid Mahmoodh): imported. |
| PASS | duplicate import refused |  |
| PASS | tampered report rejected (checksum) | Not a valid report: checksum mismatch (file changed or damaged) |
| PASS | garbage rejected |  |
| PASS | older report detected and skipped |  |
| PASS | dashboard shows imported progress |  |
| PASS | Excel export opens with openpyxl | ['MECRC478', 'Khalid Mahmoodh', 2, 1, 27] |
| PASS | backup saved |  |
| PASS | after clearing data the app starts empty (setup) |  |
| PASS | restore brings back old admin password and progress |  |
| PASS | overall report renders |  |
| PASS | every module x 7 languages: lessons opened + full quiz score | 189 ok; fails: [] |
| PASS | certificate unlocked after all modules |  |
| PASS | certificate shows name, ID, cert ID |  |
| PASS | search finds "harness" |  |
| PASS | no network requests made | [] |
| PASS | no JavaScript errors | [] |
| PASS | overdue shown to staff |  |
| PASS | M2 6/8 fails (pass mark 7) | Your score: 6 of 8 / FAILRESULT Not passed. Read the lessons again and retry. |
| PASS | M2 7/8 passes | Your score: 7 of 8 / PASSRESULT Passed |
| PASS | B6 (9 questions) 7/9 fails, pass mark 8 | Your score: 7 of 9 / FAILRESULT Not passed. Read the lessons again and retry. |
| PASS | B6 8/9 passes | Your score: 8 of 9 / PASSRESULT Passed |
| PASS | 4th attempt blocked when limit is 3 | None |
| PASS | admin practical sign-off saved |  |
| PASS | after admin reset, staff can retake and pass | Your score: 8 of 8 / PASSRESULT Passed |
| PASS | staff sees signed-off tasks |  |
| PASS | lesson photos decode | 5 images on B6 photo lesson |
| PASS | no JS errors | [] |
| PASS | trial page: Excel and backup saved through the viewer download service | tested with a stand-in for the viewer service |

## Translation checks (M1–M9, 6 languages)

- Every translated item checked automatically: same number of items as English, every number kept (native digits accepted), every form/equipment code kept (F01–F12, PPE, PAC, DAF, Nm, model names), no broken script (vowel sign after a virama or at the start of a word).
- The check found and I fixed: Arabic M4/M5 durations written as words, Arabic M4/M5 "PPE" dropped, one garbled Sinhala word in M2.
- Leftover-English scan: 0 strings left in English except measurements (e.g. "2.5 Nm", "40 °C"), which stay the same in every language on purpose.
- Quiz answer order is identical in every language: the build refuses a translation whose answer key or option count differs, and the 189-combination test scored full marks in every language.

## Not tested (could not be tested here)

- The APK: no Android SDK here, so the Gradle build, install, WebView, share sheet, file picker, print dialog, back button and the native 5-minute away signal were not run. The Java was compiled only against stub classes.
- Real phones: fonts (Sinhala, Bengali, Urdu), speed on a low-end phone, airplane mode.
- Audio: no recordings exist yet.
- Translation quality: no native speaker has checked any of it. B1–B18 are still English-only in the other 6 languages (shown in English with a notice).
- The real artifact viewer's download prompt (tested with a stand-in only); print/PDF layout.
- Lockout and away sign-out timing were simulated, not waited out.
