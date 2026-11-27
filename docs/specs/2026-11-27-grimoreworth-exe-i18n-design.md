# Grimoreworth: Portable `.exe`, `Auctionator.lua` Onboarding Screen & Bilingual (`PT-BR` / `EN`) Design

**Date:** 2026-11-27
**Project:** `wow-forever-market` (`Grimoreworth`)

## 1. Purpose & Brand Identity
Transform the WoW Forever Market web tool into **Grimoreworth**, a bilingual (`PT-BR` / `EN`) market & profession grimoire that any Windows player can launch from a single standalone **`Grimoreworth.exe`** file (with a transparent custom **World of Warcraft Forever** icon) without installing Node.js or Python.

- **Portuguese Title:** `Grimoreworth: Grimório de Mercado para Profissões`
- **English Title:** `Grimoreworth: Profession Market Grimoire`
- **Brand Emblem & Windows `.exe` Icon:** Extracted from the user-provided WoW Forever crest (`media_1795801161338_ecfb69a1.jpg`) with checkerboard background removed cleanly via border-seeded flood fill + alpha edge feathering, exported to:
  - `public/wow-forever-crest.png` (used in the header emblem box replacing `📖`, and on the entry screen)
  - `src/app/icon.png` / `public/favicon.ico` (browser tab icon)
  - `packaging/Grimoreworth.ico` (`256, 128, 64, 48, 32, 16` multi-size Windows icon embedded into `Grimoreworth.exe`)

## 2. Pre-Entry / Dedicated `Auctionator.lua` Selection Screen
1. **Initial Gate (Before Entering the Market Grimoire):**
   - Opening Grimoreworth displays the aged-parchment **Portal / `Auctionator.lua` Selection Screen** first.
   - Explicitly states that **Grimoreworth requires the `Auctionator` addon** (`Auctionator.lua`) to evaluate real Auction House prices.
   - Displays a prominent **Auction House Scan Reminder**: go to the Auction House in-game, run an Auctionator scan, and `/reload` or log out so WoW flushes `SavedVariables` to disk.
   - Features a **large central primary button** (`Escolher Auctionator.lua` / `Choose Auctionator.lua`, plus drag-and-drop) right in the middle of the parchment.
   - Underneath the central button, displays the **step-by-step folder path** (`C:\World of Warcraft\_forever_\WTF\Account\<SUA_CONTA>\SavedVariables\Auctionator.lua`) with a 1-click **"Copiar Caminho" / "Copy Path"** helper.
   - If a local WoW Forever `Auctionator.lua` is automatically detected by the local server/exe, shows a convenient secondary action (`Carregar automaticamente do meu WoW Forever detectado`) below the primary chooser, plus a `"← Voltar ao Grimório"` button whenever market data is already loaded.
2. **Header `Auctionator.lua` Button Inside the Grimoire:**
   - **Hover:** Shows a parchment tooltip reminding the user where `Auctionator.lua` is located and not to forget scanning the Auction House first.
   - **Click:** Navigates to the dedicated `Auctionator.lua` selection page (instead of immediately popping an unguided OS file dialog).

## 3. Full Bilingual (`PT-BR` / `EN`) Support & Flag Toggle Placement
- **Exact Flag Placement:** Positioned on the right side in the corner between `.desk-toolbar` and the top `"Geral"` / `"General"` side bookmark tab (matching `media_1795801597491_faa42f70.png`), as well as in the top-right corner of the `Auctionator.lua` entry screen.
- **Crisp SVG Flags:** Uses inline SVG flags for Brazil (`PT-BR`) and USA/UK (`EN`) so Windows browsers render genuine flag graphics rather than `"BR"`/`"US"` two-letter country text.
- **Complete Localization (`src/lib/i18n.ts` + `profit-engine.ts`):**
  - Translates 100% of UI chrome, onboarding instructions, profession names & descriptions, item names, zone names, monster/plant/vein target names, rarity/route/competition diagnostics, hover tooltips, and executive verdicts (`analyzeMarket(..., { locale })`).
  - Persists language preference in `localStorage` (`grimoreworth_lang`).

## 4. Standalone Single-File `Grimoreworth.exe` Architecture
- **Static Web Bundle + Embedded Native Windows Host:**
  - `scripts/build_exe.py` builds the Next.js static export (`STATIC_EXPORT=1`), packs all web assets into a compressed archive embedded as a `.NET` managed resource, and compiles `packaging/GrimoreworthLauncher.cs` via Windows built-in `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe` (`/target:winexe /win32icon:packaging\Grimoreworth.ico`).
  - Zero Node.js, Python, or third-party runtime needed on any Windows 10/11 PC.
- **Runtime Behavior of `Grimoreworth.exe`:**
  - Single-instance mutex + port file: if already running, re-clicking `Grimoreworth.exe` immediately opens a browser tab to the active `http://127.0.0.1:<port>/` instance and exits cleanly.
  - Uses `TcpListener(IPAddress.Loopback, port)` (ports `3041..3055`) — zero Administrator UAC requirement and zero Windows Firewall prompt.
  - Serves all embedded static assets plus local read-only WoW Forever discovery endpoints (`/api/local-wow-info`, `/api/local-wow-auctionator`, `/api/local-wow-syndicator`) scanning common WoW Forever install drives (`C:`, `D:`, `E:`).
  - System Tray icon (`NotifyIcon`) with `"Abrir Grimoreworth"` and `"Encerrar Grimoreworth"` menu options.
  - Output copied to `dist/Grimoreworth.exe` (and parent workspace root when present).
