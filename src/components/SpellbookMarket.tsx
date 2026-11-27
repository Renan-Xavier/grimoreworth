"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import rawDb from "@/data/forever-professions-db.json";
import { parseAuctionatorFileBytes } from "@/lib/auctionator-parser";
import {
  type Locale,
  UI_COPY,
  getMaterialName,
  getProfDesc,
  getProfName,
  getRecipeName,
  getSourceName,
  getZoneName,
} from "@/lib/i18n";
import {
  type LocalWowProbeInfo,
  fetchLocalWowAuctionator,
  probeLocalWow,
} from "@/lib/local-sync-client";
import {
  type EvaluatedMaterialRow,
  analyzeMarket,
} from "@/lib/profit-engine";
import type {
  ForeverProfessionsDatabase,
  ParsedAuctionatorData,
  ProfessionId,
} from "@/types/market";
import { AuctionatorGatePage } from "./AuctionatorGatePage";
import { ItemTooltip } from "./ItemTooltip";
import { LanguageToggle } from "./LanguageToggle";
import { ProfessionVerdictPanel } from "./ProfessionVerdictPanel";
import { WowIcon } from "./WowIcon";
import { RichTextWithMoney, WowMoney } from "./WowMoney";

const DB = rawDb as unknown as ForeverProfessionsDatabase;
const ITEMS_PER_PAGE = 8;

type SortMode = "best_overall" | "best_gather" | "best_craft" | "easiest_route";
type OverviewSubTab = "items" | "professions";
type ScreenView = "gate" | "grimoire";

function skillCapForLevel(level: number): number {
  if (level <= 12) return 75;
  if (level <= 26) return 150;
  if (level <= 40) return 225;
  return 300;
}

export function SpellbookMarket() {
  const [locale, setLocale] = useState<Locale>("pt");
  const t = UI_COPY[locale];

  // Always start on the pre-entry Auctionator.lua gate page before entering the Grimoire
  const [screenView, setScreenView] = useState<ScreenView>("gate");
  const [localProbe, setLocalProbe] = useState<LocalWowProbeInfo>({
    available: false,
  });

  const [auctionData, setAuctionData] = useState<ParsedAuctionatorData | null>(null);
  const [syncLoading, setSyncLoading] = useState<boolean>(false);
  const [gateError, setGateError] = useState<string | null>(null);
  const [uploadBtnHover, setUploadBtnHover] = useState<boolean>(false);

  const [activeTab, setActiveTab] = useState<"overview" | ProfessionId>("overview");
  const [overviewMode, setOverviewMode] = useState<OverviewSubTab>("items");
  const [maxLevel, setMaxLevel] = useState<number>(60);
  const [maxSkill, setMaxSkill] = useState<number>(300);
  const [activePreset, setActivePreset] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [sortMode, setSortMode] = useState<SortMode>("best_overall");
  const [currentPage, setCurrentPage] = useState<number>(1);

  const [hoveredRow, setHoveredRow] = useState<{
    row: EvaluatedMaterialRow;
    x: number;
    y: number;
  } | null>(null);

  // Restore saved language preference + sync browser document title
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem("grimoreworth_lang");
      if (saved === "en" || saved === "pt") {
        setLocale(saved);
      }
    } catch {
      // Ignore storage access errors
    }
  }, []);

  useEffect(() => {
    document.title = UI_COPY[locale].brandTitle;
    document.documentElement.lang = locale === "en" ? "en" : "pt-BR";
  }, [locale]);

  const handleLocaleChange = (next: Locale) => {
    setLocale(next);
    try {
      window.localStorage.setItem("grimoreworth_lang", next);
    } catch {
      // Ignore storage errors
    }
  };

  // Probe local WoW Forever presence on mount without bypassing the pre-entry Gate page
  useEffect(() => {
    void probeLocalWow().then((info) => setLocalProbe(info));
  }, []);

  // Support browser Back/Forward navigation between Gate (#auctionator) and Grimoire (#grimoire)
  const navigateToView = useCallback((view: ScreenView) => {
    setScreenView(view);
    setHoveredRow(null);
    setUploadBtnHover(false);
    if (typeof window !== "undefined") {
      const targetHash = view === "grimoire" ? "#grimoire" : "#auctionator";
      if (window.location.hash !== targetHash) {
        window.history.pushState({ view }, "", targetHash);
      }
    }
  }, []);

  useEffect(() => {
    const onPopState = () => {
      if (window.location.hash === "#grimoire" && auctionData) {
        setScreenView("grimoire");
      } else {
        setScreenView("gate");
      }
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, [auctionData]);

  const syncLocalWow = useCallback(
    async (enterGrimoireAfter = true) => {
      setSyncLoading(true);
      setGateError(null);
      try {
        const result = await fetchLocalWowAuctionator();
        if (result) {
          setAuctionData(result.parsed);
          if (result.auctionatorPath) {
            setLocalProbe((prev) => ({
              ...prev,
              available: true,
              auctionatorPath: result.auctionatorPath,
            }));
          }
          if (enterGrimoireAfter) {
            navigateToView("grimoire");
          }
        } else {
          setGateError(t.waitingFileStatus);
        }
      } catch (err) {
        setGateError(
          err instanceof Error ? err.message : "Failed to read Auctionator.lua"
        );
      } finally {
        setSyncLoading(false);
      }
    },
    [navigateToView, t.waitingFileStatus]
  );

  const handleSelectedFile = useCallback(
    async (file: File) => {
      setSyncLoading(true);
      setGateError(null);
      try {
        const buf = await file.arrayBuffer();
        const parsed = parseAuctionatorFileBytes(new Uint8Array(buf), {
          sourceLabel: file.name,
          fileModifiedIso: new Date(file.lastModified).toISOString(),
        });
        setAuctionData(parsed);
        navigateToView("grimoire");
      } catch (err) {
        setGateError(
          err instanceof Error
            ? err.message
            : locale === "en"
            ? "Invalid Auctionator.lua file. Make sure you selected SavedVariables/Auctionator.lua."
            : "Arquivo inválido. Certifique-se de selecionar o Auctionator.lua da pasta SavedVariables."
        );
      } finally {
        setSyncLoading(false);
      }
    },
    [locale, navigateToView]
  );

  const statusSubtitle = useMemo(() => {
    if (!auctionData) return t.waitingFileStatus;
    const countStr = auctionData.totalItemsScanned.toLocaleString(
      locale === "en" ? "en-US" : "pt-BR"
    );
    if (auctionData.fileModifiedIso) {
      const when = new Date(auctionData.fileModifiedIso).toLocaleString(
        locale === "en" ? "en-US" : "pt-BR"
      );
      return t.connectedStatus(auctionData.realmKey, countStr, when);
    }
    return t.uploadedStatus(auctionData.realmKey, countStr);
  }, [auctionData, locale, t]);

  const detectedMainChar = auctionData?.characters?.[0] ?? null;

  const applyPreset = (preset: string) => {
    setActivePreset(preset);
    setCurrentPage(1);
    if (preset === "my_char" && detectedMainChar) {
      const lvl = Math.max(10, detectedMainChar.level);
      setMaxLevel(lvl);
      setMaxSkill(skillCapForLevel(lvl));
    } else if (preset === "1-20") {
      setMaxLevel(20);
      setMaxSkill(125);
    } else if (preset === "21-40") {
      setMaxLevel(40);
      setMaxSkill(225);
    } else {
      setMaxLevel(60);
      setMaxSkill(300);
    }
  };

  const analysis = useMemo(() => {
    return analyzeMarket(DB, auctionData, {
      maxCharLevel: maxLevel,
      maxSkill: maxSkill,
      professionFilter: activeTab === "overview" ? "all" : activeTab,
      searchQuery,
      locale,
    });
  }, [auctionData, maxLevel, maxSkill, activeTab, searchQuery, locale]);

  const sortedRows = useMemo(() => {
    const copy = [...analysis.rows];
    if (sortMode === "best_gather") {
      copy.sort((a, b) => b.gatherCopperPerHour - a.gatherCopperPerHour);
    } else if (sortMode === "best_craft") {
      copy.sort(
        (a, b) =>
          (b.bestCraft?.gatherAndCraftCopperPerHour ?? 0) -
          (a.bestCraft?.gatherAndCraftCopperPerHour ?? 0)
      );
    } else if (sortMode === "easiest_route") {
      const rankRoute = { compact: 3, moderate: 2, spread: 1, dungeon_or_elite: 0 };
      copy.sort((a, b) => {
        const diff =
          rankRoute[b.material.routeQuality] - rankRoute[a.material.routeQuality];
        return diff !== 0
          ? diff
          : b.bestOverallCopperPerHour - a.bestOverallCopperPerHour;
      });
    } else {
      copy.sort((a, b) => b.bestOverallCopperPerHour - a.bestOverallCopperPerHour);
    }
    return copy;
  }, [analysis.rows, sortMode]);

  const totalPages = Math.max(1, Math.ceil(sortedRows.length / ITEMS_PER_PAGE));
  const safePage = Math.min(currentPage, totalPages);
  const pageRows = sortedRows.slice(
    (safePage - 1) * ITEMS_PER_PAGE,
    safePage * ITEMS_PER_PAGE
  );

  // Keyboard page navigation (← / →) inside the Grimoire
  useEffect(() => {
    if (screenView !== "grimoire") return;
    const onKey = (ev: KeyboardEvent) => {
      if (
        document.activeElement?.tagName === "INPUT" ||
        document.activeElement?.tagName === "SELECT"
      ) {
        return;
      }
      if (ev.key === "ArrowRight") {
        setCurrentPage((p) => Math.min(totalPages, p + 1));
      } else if (ev.key === "ArrowLeft") {
        setCurrentPage((p) => Math.max(1, p - 1));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [screenView, totalPages]);

  const activeProfMeta =
    activeTab === "overview"
      ? null
      : DB.professions.find((p) => p.id === activeTab) ?? null;
  const activeProfVerdict =
    activeTab === "overview"
      ? null
      : analysis.verdicts.find((v) => v.profession.id === activeTab) ?? null;

  return (
    <div className="desk-shell">
      {/* Top Wooden Desk Control Bar */}
      <header className="desk-toolbar">
        <div
          className="desk-brand"
          onClick={() => {
            if (auctionData) navigateToView("grimoire");
          }}
          style={{ cursor: auctionData ? "pointer" : "default" }}
        >
          <div className="desk-brand-emblem">
            <img
              src="/wow-forever-crest.png"
              alt="World of Warcraft Forever"
              className="desk-brand-crest-img"
            />
          </div>
          <div>
            <h1>{t.brandTitle}</h1>
            <p>{statusSubtitle}</p>
          </div>
        </div>

        <div className="desk-actions">
          {localProbe.available && (
            <button
              type="button"
              className="wow-btn"
              onClick={() => void syncLocalWow(true)}
              disabled={syncLoading}
            >
              🔄 {syncLoading ? t.syncBtnLoading : t.syncBtnIdle}
            </button>
          )}

          {/* Hover Tooltip + Click Opens Dedicated Auctionator.lua Page */}
          <div
            className="upload-btn-anchor"
            onMouseEnter={() => setUploadBtnHover(true)}
            onMouseLeave={() => setUploadBtnHover(false)}
          >
            <button
              type="button"
              className={`wow-btn ${
                screenView === "gate" ? "" : "wow-btn-secondary"
              }`}
              onClick={() => navigateToView("gate")}
              onFocus={() => setUploadBtnHover(true)}
              onBlur={() => setUploadBtnHover(false)}
            >
              📂 {t.uploadBtnLabel}
            </button>

            {uploadBtnHover && screenView === "grimoire" && (
              <div className="btn-hover-tooltip" role="tooltip">
                <strong>{t.uploadBtnHoverTitle}</strong>
                <p>{t.uploadBtnHoverBody}</p>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Right-Corner Language Flag Slot on Gate View */}
      {screenView === "gate" && (
        <div className="gate-lang-corner-row">
          <LanguageToggle locale={locale} onChange={handleLocaleChange} />
        </div>
      )}

      {screenView === "gate" ? (
        <AuctionatorGatePage
          locale={locale}
          localProbe={localProbe}
          hasExistingData={Boolean(auctionData)}
          loading={syncLoading}
          errorMessage={gateError}
          onSelectFile={(file) => void handleSelectedFile(file)}
          onQuickLoadLocal={() => void syncLocalWow(true)}
          onBackToGrimoire={() => navigateToView("grimoire")}
        />
      ) : (
        /* Open Spellbook Tome + Right Side Profession Tabs */
        <div className="tome-wrapper">
          <main className="tome-leather-frame">
            <div className="parchment-sheet">
              <div className="parchment-content">
                {/* Chapter Title & Ornamental Divider */}
                <div className="spellbook-header">
                  <div className="spellbook-title-group">
                    <h2>
                      {activeProfMeta
                        ? getProfName(activeProfMeta, locale)
                        : t.allProfessionsTitle}
                    </h2>
                    <p className="spellbook-subtitle">
                      {activeProfMeta
                        ? getProfDesc(activeProfMeta, locale)
                        : t.allProfessionsSubtitle}
                    </p>
                  </div>

                  {activeTab === "overview" && (
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                      <button
                        type="button"
                        className={`paper-pill-btn ${
                          overviewMode === "items" ? "active" : ""
                        }`}
                        onClick={() => setOverviewMode("items")}
                      >
                        {t.subTabItems(sortedRows.length)}
                      </button>
                      <button
                        type="button"
                        className={`paper-pill-btn ${
                          overviewMode === "professions" ? "active" : ""
                        }`}
                        onClick={() => setOverviewMode("professions")}
                      >
                        {t.subTabProfessions}
                      </button>
                    </div>
                  )}
                </div>

                <div className="spellbook-ornament-rule" aria-hidden="true">
                  <span className="spellbook-ornament-curl">❧</span>
                  <div className="spellbook-ornament-line" />
                </div>

                {/* Filter Ribbon Stamped on Parchment */}
                <div className="parchment-filters">
                  <div className="level-presets">
                    <span className="preset-label">{t.bracketLabel}</span>
                    <button
                      type="button"
                      className={`paper-pill-btn ${
                        activePreset === "all" ? "active" : ""
                      }`}
                      onClick={() => applyPreset("all")}
                    >
                      {t.presetAll}
                    </button>
                    {detectedMainChar && (
                      <button
                        type="button"
                        className={`paper-pill-btn ${
                          activePreset === "my_char" ? "active" : ""
                        }`}
                        onClick={() => applyPreset("my_char")}
                      >
                        {t.presetMyChar(
                          detectedMainChar.name,
                          detectedMainChar.level
                        )}
                      </button>
                    )}
                    <button
                      type="button"
                      className={`paper-pill-btn ${
                        activePreset === "1-20" ? "active" : ""
                      }`}
                      onClick={() => applyPreset("1-20")}
                    >
                      {t.presetBeginner}
                    </button>
                    <button
                      type="button"
                      className={`paper-pill-btn ${
                        activePreset === "21-40" ? "active" : ""
                      }`}
                      onClick={() => applyPreset("21-40")}
                    >
                      {t.presetMid}
                    </button>

                    <label
                      style={{
                        fontSize: "0.88rem",
                        color: "#4a2e14",
                        marginLeft: 6,
                        display: "inline-flex",
                        alignItems: "center",
                        gap: 4,
                      }}
                    >
                      {t.maxLevelLabel}
                      <input
                        type="number"
                        min={1}
                        max={60}
                        value={maxLevel}
                        onChange={(e) => {
                          const v = Math.min(
                            60,
                            Math.max(1, Number(e.target.value) || 1)
                          );
                          setMaxLevel(v);
                          setActivePreset("custom");
                          setCurrentPage(1);
                        }}
                        className="paper-input"
                        style={{ width: 54, padding: "3px 6px" }}
                      />
                    </label>

                    <label
                      style={{
                        fontSize: "0.88rem",
                        color: "#4a2e14",
                        display: "inline-flex",
                        alignItems: "center",
                        gap: 4,
                      }}
                    >
                      {t.skillLabel}
                      <input
                        type="number"
                        min={1}
                        max={300}
                        step={25}
                        value={maxSkill}
                        onChange={(e) => {
                          const v = Math.min(
                            300,
                            Math.max(1, Number(e.target.value) || 1)
                          );
                          setMaxSkill(v);
                          setActivePreset("custom");
                          setCurrentPage(1);
                        }}
                        className="paper-input"
                        style={{ width: 62, padding: "3px 6px" }}
                      />
                    </label>
                  </div>

                  <div className="search-and-sort">
                    <input
                      type="search"
                      placeholder={t.searchPlaceholder}
                      value={searchQuery}
                      onChange={(e) => {
                        setSearchQuery(e.target.value);
                        setCurrentPage(1);
                      }}
                      className="paper-input"
                      style={{ minWidth: 235 }}
                    />
                    <select
                      value={sortMode}
                      onChange={(e) => {
                        setSortMode(e.target.value as SortMode);
                        setCurrentPage(1);
                      }}
                      className="paper-select"
                      aria-label={t.sortAria}
                    >
                      <option value="best_overall">{t.sortOverall}</option>
                      <option value="best_gather">{t.sortGather}</option>
                      <option value="best_craft">{t.sortCraft}</option>
                      <option value="easiest_route">{t.sortRoute}</option>
                    </select>
                  </div>
                </div>

                {/* Executive Verdict Strip */}
                {activeTab === "overview" ? (
                  <div className="verdict-banner-grid">
                    <div className="verdict-parchment-card">
                      <div className="verdict-card-kicker">{t.cardBestGather}</div>
                      <div className="verdict-card-headline">
                        <strong>
                          {analysis.bestGatheringProf
                            ? getProfName(
                                analysis.bestGatheringProf.profession,
                                locale
                              )
                            : "—"}
                        </strong>
                        <span className="ink-badge verdict-seal-excellent">
                          <WowMoney
                            copper={
                              analysis.bestGatheringProf
                                ?.headlineCopperPerHour ?? 0
                            }
                            perHour
                          />
                        </span>
                      </div>
                      <p className="verdict-card-desc">
                        {analysis.bestGatheringProf ? (
                          <RichTextWithMoney
                            text={analysis.bestGatheringProf.analysisTextPt}
                          />
                        ) : (
                          t.cardSyncPrompt
                        )}
                      </p>
                    </div>

                    <div className="verdict-parchment-card">
                      <div className="verdict-card-kicker">{t.cardBestCraft}</div>
                      <div className="verdict-card-headline">
                        <strong>
                          {analysis.bestCraftingProf
                            ? getProfName(
                                analysis.bestCraftingProf.profession,
                                locale
                              )
                            : "—"}
                        </strong>
                        <span className="ink-badge verdict-seal-excellent">
                          <WowMoney
                            copper={
                              analysis.bestCraftingProf
                                ?.headlineCopperPerHour ?? 0
                            }
                            perHour
                          />
                        </span>
                      </div>
                      <p className="verdict-card-desc">
                        {analysis.bestCraftingProf ? (
                          <RichTextWithMoney
                            text={analysis.bestCraftingProf.analysisTextPt}
                          />
                        ) : (
                          t.cardSyncPrompt
                        )}
                      </p>
                    </div>

                    <div className="verdict-parchment-card">
                      <div className="verdict-card-kicker">{t.cardLwCheck}</div>
                      <div className="verdict-card-headline">
                        <strong>
                          {analysis.leatherworkingVerdict?.verdictBadgePt ?? "—"}
                        </strong>
                        <span
                          className={`ink-badge ${
                            analysis.leatherworkingVerdict?.verdictTier ===
                            "excellent"
                              ? "verdict-seal-excellent"
                              : analysis.leatherworkingVerdict?.verdictTier ===
                                "situational"
                              ? "verdict-seal-situational"
                              : "verdict-seal-weak"
                          }`}
                        >
                          <WowMoney
                            copper={
                              analysis.leatherworkingVerdict
                                ?.headlineCopperPerHour ?? 0
                            }
                            perHour
                          />
                        </span>
                      </div>
                      <p className="verdict-card-desc">
                        {analysis.leatherworkingVerdict ? (
                          <RichTextWithMoney
                            text={analysis.leatherworkingVerdict.analysisTextPt}
                          />
                        ) : (
                          t.cardLwPrompt
                        )}
                      </p>
                    </div>
                  </div>
                ) : (
                  activeProfVerdict && (
                    <div
                      className="verdict-parchment-card"
                      style={{ marginBottom: 18 }}
                    >
                      <div className="verdict-card-kicker">{t.cardProfDiag}</div>
                      <div className="verdict-card-headline">
                        <strong>
                          {getProfName(activeProfVerdict.profession, locale)} —{" "}
                          {activeProfVerdict.verdictBadgePt}
                        </strong>
                        <span className="ink-badge verdict-seal-excellent">
                          {t.peakPrefix}{" "}
                          <WowMoney
                            copper={activeProfVerdict.headlineCopperPerHour}
                            perHour
                          />
                        </span>
                      </div>
                      <p className="verdict-card-desc">
                        <RichTextWithMoney
                          text={activeProfVerdict.analysisTextPt}
                        />
                      </p>
                    </div>
                  )
                )}

                {/* Main Content: Either 12 Professions Overview OR 2-Column Spellbook Item Grid */}
                {activeTab === "overview" && overviewMode === "professions" ? (
                  <ProfessionVerdictPanel
                    verdicts={analysis.verdicts}
                    locale={locale}
                    onSelectProfession={(profId) => {
                      setActiveTab(profId);
                      setCurrentPage(1);
                    }}
                  />
                ) : pageRows.length === 0 ? (
                  <div
                    style={{
                      padding: "46px 20px",
                      textAlign: "center",
                      color: "#5a3b1e",
                      fontSize: "1.08rem",
                    }}
                  >
                    {t.emptyRowsMsg}
                  </div>
                ) : (
                  <div className="spellbook-two-col">
                    {pageRows.map((row, idx) => {
                      const src = row.activeSource;
                      const craft = row.bestCraft;
                      const craftWins = row.recommendation === "craft";
                      const matName = getMaterialName(row.material, locale);

                      return (
                        <article
                          key={row.material.itemId}
                          className="spellbook-slot"
                          onMouseEnter={(ev) =>
                            setHoveredRow({
                              row,
                              x: ev.clientX,
                              y: ev.clientY,
                            })
                          }
                          onMouseMove={(ev) =>
                            setHoveredRow({
                              row,
                              x: ev.clientX,
                              y: ev.clientY,
                            })
                          }
                          onMouseLeave={() => setHoveredRow(null)}
                        >
                          <WowIcon
                            icon={row.material.icon}
                            alt={matName}
                            glow={
                              safePage === 1 &&
                              idx < 2 &&
                              row.bestOverallCopperPerHour > 0
                            }
                          />

                          <div className="slot-body">
                            <div className="slot-top-row">
                              <h3 className="slot-title">{matName}</h3>
                              <span
                                className={`ink-badge badge-${row.material.rarity}`}
                              >
                                {t.rarity[row.material.rarity]}
                              </span>
                            </div>

                            <div className="slot-submeta">
                              <span>
                                {getProfName(row.professionMeta, locale)}{" "}
                                {row.material.requiredSkill}
                              </span>
                              <span>·</span>
                              <span>
                                {t.unitShort}{" "}
                                {row.unitGrossPrice > 0 ? (
                                  <WowMoney copper={row.unitGrossPrice} />
                                ) : (
                                  <strong>{t.noAhShort}</strong>
                                )}
                              </span>
                              {row.availableOnAh > 0 && (
                                <>
                                  <span>·</span>
                                  <span>{t.onAhCount(row.availableOnAh)}</span>
                                </>
                              )}
                            </div>

                            {src && (
                              <p className="slot-target-line">
                                <strong>{t.sourceAction[src.type]}:</strong>{" "}
                                {getSourceName(src, locale)} —{" "}
                                <em>{getZoneName(src, locale)}</em> (Lv{" "}
                                {src.minLevel}–{src.maxLevel})
                              </p>
                            )}

                            {/* Side-by-Side Gather Raw vs Craft with 3-coin WoW icons */}
                            <div className="slot-rates-strip">
                              <span
                                className={`rate-pill ${
                                  !craftWins && row.gatherCopperPerHour > 0
                                    ? "winner"
                                    : ""
                                }`}
                              >
                                {t.gatherPillPrefix}{" "}
                                <WowMoney
                                  copper={row.gatherCopperPerHour}
                                  perHour
                                />
                              </span>

                              {craft && craft.gatherAndCraftCopperPerHour > 0 ? (
                                <span
                                  className={`rate-pill ${
                                    craftWins ? "winner" : ""
                                  }`}
                                >
                                  {t.craftPillPrefix(
                                    getRecipeName(craft.recipe, locale)
                                  )}{" "}
                                  <WowMoney
                                    copper={craft.gatherAndCraftCopperPerHour}
                                    perHour
                                  />
                                </span>
                              ) : (
                                <span
                                  style={{
                                    fontSize: "0.83rem",
                                    color: "#6a4826",
                                  }}
                                >
                                  {row.recommendationLabelPt}
                                </span>
                              )}
                            </div>
                          </div>
                        </article>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Authentic Bottom Right Spellbook Pagination */}
              <footer className="spellbook-footer">
                <div className="spellbook-footer-note">{t.footerTip}</div>

                {!(activeTab === "overview" && overviewMode === "professions") && (
                  <div className="spellbook-pagination">
                    <span className="spellbook-page-label">
                      {t.pageCounter(safePage, totalPages)}
                    </span>
                    <button
                      type="button"
                      className="page-arrow-btn"
                      disabled={safePage <= 1}
                      onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                      aria-label={t.prevPageAria}
                    >
                      ◀
                    </button>
                    <button
                      type="button"
                      className="page-arrow-btn"
                      disabled={safePage >= totalPages}
                      onClick={() =>
                        setCurrentPage((p) => Math.min(totalPages, p + 1))
                      }
                      aria-label={t.nextPageAria}
                    >
                      ▶
                    </button>
                  </div>
                )}
              </footer>
            </div>
          </main>

          {/* Right-Edge Bookmark Tabs + Right-Corner Language Flag Switcher above "Geral" */}
          <nav className="spellbook-side-tabs" aria-label={t.professionsNavAria}>
            <div className="side-tabs-lang-slot">
              <LanguageToggle locale={locale} onChange={handleLocaleChange} />
            </div>

            <button
              type="button"
              className={`side-tab-btn ${activeTab === "overview" ? "active" : ""}`}
              onClick={() => {
                setActiveTab("overview");
                setCurrentPage(1);
              }}
            >
              <WowIcon
                icon="inv_misc_book_09"
                alt={t.generalTab}
                className="side-tab-icon"
              />
              <span>{t.generalTab}</span>
            </button>

            {DB.professions.map((prof) => {
              const pName = getProfName(prof, locale);
              return (
                <button
                  key={prof.id}
                  type="button"
                  className={`side-tab-btn ${
                    activeTab === prof.id ? "active" : ""
                  }`}
                  onClick={() => {
                    setActiveTab(prof.id);
                    setCurrentPage(1);
                  }}
                >
                  <WowIcon
                    icon={prof.icon}
                    alt={pName}
                    className="side-tab-icon"
                  />
                  <span>{pName}</span>
                </button>
              );
            })}
          </nav>
        </div>
      )}

      {hoveredRow && screenView === "grimoire" && (
        <ItemTooltip
          row={hoveredRow.row}
          x={hoveredRow.x}
          y={hoveredRow.y}
          locale={locale}
        />
      )}
    </div>
  );
}
