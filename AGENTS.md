# Development Guidelines — La Rockola del Carpincho

## 🎯 Target Platforms & Distribution

- **First-Class Targets**: Linux (`x86_64` AppImage), Windows (`x86_64` portable ZIP / `.exe`), and Android (`arm64-v8a`).
- **Frictionless Releases**:
  - Releases must be self-contained and effortless for the end user (click and run).
  - External binaries (`mpv`, `ffmpeg`, `yt-dlp`) must be detected, downloaded, or updated automatically when missing on portable platforms.
  - Mood/BPM analysis uses `ffmpeg` and audio metadata tags with graceful degradation (hiding advanced mood features in the UI when unavailable without breaking basic playback).

---

## 🧉 Identity & Tone

- User-facing logs, CLI setup wizards, and UI copy embrace an authentic, friendly Argentine tone (_"ojo al piojo"_, _"joyita"_, _"cortala de una"_, _"más manija"_).
- Internal code remains clean, modular, and strongly typed.
- Every script/file must have a header comment explaining what it does and how to use it.
- Every comment must be in Argentine Spanish.
- Documentation, guides, and READMEs stay in Spanish.
- Carpincho-inspired warm amber/stone colorscheme.
- Conventional commits with title AND body in Argentine Spanish (friendly Argentine tone); never add `Co-Authored-By` or AI attribution.

### 📻 Radio Editorial Line & Humor Variety

Radio humor works when it sounds like a coherent place with riverside identity and living characters. To keep the dial fresh:

- **Avoid fixed formulas**: Do not overuse the recurring "mate + capybara in the water + laziness" joke. Thematic variety keeps surprises alive.
- **Diversify comedic mechanisms**:
  - **Deadpan solemn announcements**: News read with absolute seriousness contrasting with an absurd situation.
  - **Absurd bureaucratic notices**: Official town announcements, municipal edicts, communal resolutions, cadastre records, and council minutes.
  - **Genuine listener dedications**: Believable everyday messages from the delta and Greater Buenos Aires (toll workers, cold storage plants, repair shops, electric co-ops).
  - **Town gossip & radio drama with recurring characters**: Narrative continuity with familiar neighbors (Don Anselmo, Doña Gladys, Cacho from the tire shop, Pocho the boatman, Romualdo, the retired commissioner).
  - **Surreal interruptions & dry transitions**: Brief cryptic interference, booth notices, and direct song handoffs.
- **Do not monopolize with capybaras**: Give airtime to the town, neighbors, and the whole basin ecosystem.
- **Add variety**: Prefer enriching and diversifying the repertoire over trimming content. Every phrase in the banks must be reachable and audited against dead code.
- **Preload**: Ensure new phrases can be preloaded cleanly.

---

## 🏗️ Architecture & Technical Overview

- **Backend** (`server.py`, `app/`):
  - FastAPI + WebSockets for instant state synchronization and real-time remote controls.
  - **Playback Engine**: Asynchronous MPV controller (`AsyncMpvController`) over JSON IPC sockets.
  - **Database & Library**: SQLite (`rockola.db`) with smart file-hash caching, acoustic fingerprint reconciliation (`fpcalc`), and non-blocking background scanning.
- **Frontend** (`src/`):
  - Vue 3 + TypeScript + Vite + Tailwind CSS.
  - **State Management**: Do NOT duplicate local state in components for shared playback, volume, queue, or server capability flags.
- **Android & ADB Utilities** (`android/`):
  - `deploy.sh`: builds release APK (incremental, `--force`, `--flavor arm64|x86_64`) and installs over ADB (USB/TCP).
- **Backward Compatibility**:
  - Backward compatibility is NOT required: prioritize clean, modern architectures, removing dead code, legacy flags, and obsolete fallbacks instead of keeping redundant shims.

---

## ✅ Mandatory Verification & Quality Standards

Whenever changes are made to Python backend, frontend, or Android code, **always** execute the complete quality suite before finalizing:

1. **Formatting**:
   - Python: `ruff format .`
   - Frontend: `npm run format`
2. **Linting**:
   - Python: `ruff check .`
   - Frontend: `npm run lint`
3. **Compilation & Build**:
   - Python: `python3 -m compileall -q server.py scripts/ tests/`
   - Frontend: `npm run build`
   - Android (APK): `npm run android:install`
4. **Testing**:
   - Python: `pytest`
   - Frontend: `npm test`
   - Android (JVM): `./android/gradlew -p android testArm64DebugUnitTest`
   - Android E2E on a real device (when connected via `adb`): `python3 scripts/test_android_e2e.py --if-available`
5. **Commit**: After completing and verifying each change, create a conventional commit with both title and body in Argentine Spanish (friendly Argentine tone); never add `Co-Authored-By` or AI attribution.

### Force TDD

Whenever changes are about to be made, first create the tests, make sure they fail, and then start implementing the changes.
