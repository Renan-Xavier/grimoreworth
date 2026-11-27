# Grimoreworth Portable EXE, Onboarding Page & Bilingual (`PT-BR`/`EN`) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebrand to **Grimoreworth**, add the dedicated pre-entry `Auctionator.lua` selection page + hover tooltip, add full `PT-BR`/`EN` bilingual support with the right-corner flag toggle, replace the header emblem with the transparent WoW Forever crest, and compile a standalone single-file `Grimoreworth.exe` for any Windows 10/11 PC.

**Architecture:** Clean transparent PNG/ICO assets are generated via Python Pillow from the uploaded WoW Forever crest. `src/lib/i18n.ts` and `src/lib/profit-engine.ts` become locale-aware (`"pt" | "en"`), using existing `nameEn`/`zoneNameEn` fields in `forever-professions-db.json` plus dynamic localized diagnostics. `scripts/build_exe.py` builds a static Next.js export and embeds all assets into a single C# `.NET Framework 4.x` GUI executable (`Grimoreworth.exe`) serving `127.0.0.1` via `TcpListener` and opening the user's default browser.

**Tech Stack:** Next.js 15, React 19, TypeScript, Node test runner, Python 3 + Pillow, Windows `.NET Framework 4.x` `csc.exe` (`System.Windows.Forms`, `TcpListener`, `GZipStream` / embedded ZIP).

**Spec:** `docs/specs/2026-11-27-grimoreworth-exe-i18n-design.md`

## Global Constraints
- Never modify any file inside `C:\World of Warcraft\_forever_`.
- Currency < 1 Gold (`< 10,000` copper) always starts at Silver (`0g` never shown); 3D coin icons used everywhere.
- Site title: `Grimoreworth: Grimório de Mercado para Profissões` (PT-BR) / `Grimoreworth: Profession Market Grimoire` (EN).
- Standalone `Grimoreworth.exe` must run on `127.0.0.1` without Admin UAC or Node.js dependency.

## Review Focus
- Fake checkerboard inside closed letter counters (`O`, `R`, `A`, `D` in `WORLD OF WARCRAFT FOREVER`) must also become transparent while preserving the white/cream letter faces of `FOREVER`.
- Clicking `Auctionator.lua` inside the Grimoire when prices are already loaded must allow returning (`Voltar ao Grimório` / `Back to Grimoire`) without forcing a re-upload.
- Switching `PT-BR` ↔ `EN` must update `document.title`, item names, monster/herb targets, zone names, hover tooltips, and profession verdicts immediately without losing loaded `Auctionator.lua` data.
- Double-clicking `Grimoreworth.exe` twice must reuse the running server and open the browser rather than crashing on port conflict.
- Both live Next.js server (`localhost:3040`) and standalone `Grimoreworth.exe` (`127.0.0.1:3041+`) must support local WoW Forever auto-detection as well as manual `.lua` selection.

---

### Task 1: Transparent WoW Forever Crest Assets (`.png` + `.ico`)
**Files:**
- Create: `scripts/generate_icons.py`
- Create: `public/wow-forever-crest.png`
- Create: `src/app/icon.png`
- Create: `packaging/Grimoreworth.ico`

- [ ] **Step 1:** Write `scripts/generate_icons.py` to remove the outer dark capture border and neutral gray/white checkerboard background (including enclosed checkerboard counters inside `O`/`R`/`A` if neutral gray/white outside the bronze outline) while preserving the warm cream/gold `FOREVER` typography, crop tightly to square with balanced padding, and export `public/wow-forever-crest.png` (`256x256`), `src/app/icon.png` (`128x128`), and multi-resolution `packaging/Grimoreworth.ico`.
- [ ] **Step 2:** Run `python scripts/generate_icons.py` and visually inspect `public/wow-forever-crest.png` via `read_file`.

### Task 2: Locale-Aware Profit Engine & Bilingual Dictionary (`PT-BR` / `EN`)
**Files:**
- Create: `src/lib/i18n.ts`
- Modify: `src/lib/profit-engine.ts`
- Modify: `tests/profit-engine.test.mts`

- [ ] **Step 1:** Add failing tests in `tests/profit-engine.test.mts` asserting `analyzeMarket(DB, mockAh, { locale: "en" })` outputs English profession verdicts, recommendation labels, process summaries (`->`), and market feedback while keeping identical copper/h math and `[[MONEY:...]]` tokens.
- [ ] **Step 2:** Run `npm test` and confirm RED failure on `locale: "en"`.
- [ ] **Step 3:** Implement `Locale = "pt" | "en"` helpers in `src/lib/i18n.ts` (including localized diagnostic generators for rarity, route quality, demand notes, UI copy, and inline SVG flag components) and update `src/lib/profit-engine.ts` to localize strings based on `filters.locale ?? "pt"`.
- [ ] **Step 4:** Run `npm test` and confirm GREEN pass.

### Task 3: Local Raw Sync Compatibility Endpoint + Entry Screen + Flag Toggle + Emblem UI
**Files:**
- Modify: `src/app/api/sync-wow/route.ts`
- Create: `src/components/LanguageToggle.tsx`
- Create: `src/components/AuctionatorGatePage.tsx`
- Modify: `src/components/ItemTooltip.tsx`
- Modify: `src/components/ProfessionVerdictPanel.tsx`
- Modify: `src/components/SpellbookMarket.tsx`
- Modify: `src/app/layout.tsx`
- Modify: `src/app/globals.css`

- [ ] **Step 1:** Update `/api/sync-wow` (and client sync helper) so both Next.js server mode and `Grimoreworth.exe` (`/api/local-wow-info` + `/api/local-wow-auctionator` + `/api/local-wow-syndicator`) expose detected `auctionatorPath` without immediately bypassing the Entry Gate page on initial visit.
- [ ] **Step 2:** Create `LanguageToggle.tsx` with crisp inline SVG Brazil / USA flags and place it on the right corner between `.desk-toolbar` and the `"Geral"` / `"General"` side tab (plus top-right of the Entry Gate page).
- [ ] **Step 3:** Create `AuctionatorGatePage.tsx` showing the WoW Forever crest, Grimoreworth bilingual title, mandatory `Auctionator` addon notice, Auction House scan + `/reload` warning banner, huge central `Escolher Auctionator.lua` / `Choose Auctionator.lua` button (with drag-and-drop), copyable `WTF\Account\<CONTA>\SavedVariables\Auctionator.lua` path guide underneath, optional 1-click load if local WoW Forever is detected, and `"← Voltar ao Grimório"` when data is already loaded.
- [ ] **Step 4:** Update `SpellbookMarket.tsx`, `ItemTooltip.tsx`, `ProfessionVerdictPanel.tsx`, `layout.tsx`, and `globals.css` with the transparent WoW Forever emblem in `.desk-brand-emblem`, hover tooltip + page navigation on the header `Auctionator.lua` button, and 100% bilingual rendering.

### Task 4: Standalone Single-File `Grimoreworth.exe` Compiler & Packager
**Files:**
- Modify: `next.config.ts`
- Create: `packaging/GrimoreworthLauncher.cs`
- Create: `scripts/build_exe.py`
- Modify: `package.json`

- [ ] **Step 1:** Configure `next.config.ts` to enable `output: "export"` when `process.env.STATIC_EXPORT === "1"`.
- [ ] **Step 2:** Implement `packaging/GrimoreworthLauncher.cs` (`winexe`, single-instance `Mutex`, `TcpListener` on `127.0.0.1:3041..3055`, embedded ZIP asset server, `/api/local-wow-info`, `/api/local-wow-auctionator`, `/api/local-wow-syndicator`, `NotifyIcon` tray menu, auto-launch default browser).
- [ ] **Step 3:** Implement `scripts/build_exe.py` to build the static Next.js bundle, pack `out/` into `packaging/webbundle.zip`, compile `Grimoreworth.exe` with `csc.exe /target:winexe /win32icon:packaging\Grimoreworth.ico /resource:packaging\webbundle.zip,WebBundle.zip`, and output to `dist/Grimoreworth.exe`.

### Task 5: Full End-to-End Verification (Tests, Next.js Live Server & `Grimoreworth.exe`)
- [ ] **Step 1:** Run `npm test`, `npm run build:exe`, and rebuild/restart live server on `localhost:3040`.
- [ ] **Step 2:** Test `Grimoreworth.exe` execution (verify process starts cleanly, serves HTML + `/api/local-wow-info` with HTTP 200, then close test instance cleanly) AND verify the full UI flow (Entry page, hover tooltip on `Auctionator.lua` button, clicking `Auctionator.lua` button, PT-BR ↔ EN flag toggle in right corner, WoW Forever emblem, zero layout overflow) via browser subagent.
