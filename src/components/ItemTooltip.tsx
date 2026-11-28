"use client";

import React, { useLayoutEffect, useRef, useState } from "react";
import {
  type Locale,
  UI_COPY,
  getDemandNote,
  getMaterialName,
  getProfName,
  getRarityNote,
  getRecipeName,
  getRouteNote,
  getSourceName,
  getZoneName,
} from "@/lib/i18n";
import type { EvaluatedMaterialRow } from "@/lib/profit-engine";
import { RichTextWithMoney, WowMoney } from "./WowMoney";

const RARITY_CLS = {
  common: "tt-highlight-good",
  uncommon: "tt-highlight-good",
  rare: "tt-highlight-warn",
  very_rare: "tt-highlight-danger",
} as const;

const ROUTE_CLS = {
  compact: "tt-highlight-good",
  moderate: "tt-highlight-warn",
  spread: "tt-highlight-danger",
  dungeon_or_elite: "tt-highlight-danger",
} as const;

const COMP_CLS = {
  low: "tt-highlight-good",
  medium: "tt-highlight-warn",
  high: "tt-highlight-danger",
  extreme: "tt-highlight-danger",
} as const;

interface ItemTooltipProps {
  row: EvaluatedMaterialRow;
  x: number;
  y: number;
  locale: Locale;
}

export function ItemTooltip({ row, x, y, locale }: ItemTooltipProps) {
  const t = UI_COPY[locale];
  const { material, bestCraft, bestBuyCraft } = row;

  const ref = useRef<HTMLDivElement | null>(null);
  const [measuredH, setMeasuredH] = useState<number>(600);

  useLayoutEffect(() => {
    if (ref.current) {
      setMeasuredH(ref.current.offsetHeight);
    }
  }, [row, locale]);

  const winW = typeof window !== "undefined" ? window.innerWidth : 1280;
  const winH = typeof window !== "undefined" ? window.innerHeight : 800;
  const tooltipW = 430;

  const left =
    x + 22 + tooltipW > winW - 14 ? Math.max(12, x - tooltipW - 18) : x + 20;
  const top =
    y - 16 + measuredH > winH - 12
      ? Math.max(12, winH - measuredH - 12)
      : Math.max(12, y - 16);

  return (
    <div
      ref={ref}
      className="parchment-tooltip-backdrop"
      style={{
        left: `${left}px`,
        top: `${top}px`,
        maxHeight: "calc(100vh - 24px)",
        overflowY: "auto",
      }}
      role="tooltip"
    >
      <div className="tt-header">
        <div>
          <div className="tt-title">{getMaterialName(material, locale)}</div>
          <div className="tt-sub">
            {getProfName(row.professionMeta, locale)} (Skill {material.requiredSkill}+) ·{" "}
            {t.ttRecLevel} {material.recommendedCharLevel}+ · {t.ttAhPrice}{" "}
            {row.unitGrossPrice > 0 ? (
              <WowMoney copper={row.unitGrossPrice} />
            ) : (
              <strong>{t.ttNoScan}</strong>
            )}{" "}
            {row.sellChannel === "vendor" && t.ttNpcPaysMore}
          </div>
        </div>
      </div>

      {/* Section 1: Rarity, Competition & Route Optimization Feedback */}
      <div>
        <div className="tt-section-title">{t.ttSectionField}</div>
        <div className="tt-diag-row">
          <span>🔎</span>
          <div>
            <span className={RARITY_CLS[material.rarity]}>
              {t.rarityLong[material.rarity]}:
            </span>{" "}
            {getRarityNote(material, locale)}
          </div>
        </div>
        <div className="tt-diag-row">
          <span>🗺️</span>
          <div>
            <span className={ROUTE_CLS[material.routeQuality]}>
              {t.routeLong[material.routeQuality]}:
            </span>{" "}
            {getRouteNote(material, locale)}
          </div>
        </div>
        <div className="tt-diag-row">
          <span>⚔️</span>
          <div>
            <span className={COMP_CLS[row.effectiveCompetition]}>
              {t.compLong[row.effectiveCompetition]}:
            </span>{" "}
            <RichTextWithMoney text={row.marketFeedbackPt} />
          </div>
        </div>
      </div>

      {/* Section 2: Direct Monster / Plant / Node Targets */}
      {material.bestSources.length > 0 && (
        <div className="tt-section">
          <div className="tt-section-title">{t.ttSectionTargets}</div>
          {material.bestSources.slice(0, 3).map((src, idx) => (
            <div key={`${src.zoneId}-${src.targetId}-${idx}`} className="tt-diag-row">
              <span>{idx === 0 ? "🎯" : "•"}</span>
              <div>
                <strong>{t.targetVerb[src.type]}:</strong>{" "}
                {getSourceName(src, locale)} (Lv {src.minLevel}–{src.maxLevel}){" "}
                {locale === "en" ? "in" : "em"}{" "}
                <strong>{getZoneName(src, locale)}</strong>
                {src.coordsHint ? ` [${src.coordsHint}]` : ""} ·{" "}
                <span style={{ color: "#c9b089" }}>
                  {t.ttSpawnsUnit(
                    src.spawnCount,
                    Math.round(src.actionsPerHour * src.yieldPerAction)
                  )}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Section 3: Hourly Comparison Gather Raw vs Craft */}
      <div className="tt-section">
        <div className="tt-section-title">{t.ttSectionMath}</div>
        <div className="tt-diag-row">
          <span>💰</span>
          <div>
            <strong>{t.ttOnlyGather}</strong>{" "}
            <span className="tt-highlight-good">
              <WowMoney copper={row.gatherCopperPerHour} perHour />
            </span>{" "}
            ({t.ttUnitsNet(row.unitsPerHour)}
            <WowMoney copper={row.unitNetSaleCopper} />
            {t.ttNetSuffix})
          </div>
        </div>

        {bestCraft ? (
          <div className="tt-diag-row">
            <span>⚒️</span>
            <div>
              <strong>
                {t.ttGatherAndCraft(
                  bestCraft.professionNamePt,
                  getRecipeName(bestCraft.recipe, locale)
                )}
              </strong>{" "}
              <span
                className={
                  bestCraft.gatherAndCraftCopperPerHour > row.gatherCopperPerHour
                    ? "tt-highlight-good"
                    : "tt-highlight-warn"
                }
              >
                <WowMoney
                  copper={bestCraft.gatherAndCraftCopperPerHour}
                  perHour
                />
              </span>
              <div style={{ fontSize: "0.82rem", color: "#cbaf84", marginTop: 2 }}>
                {t.ttProcessPrefix} {bestCraft.processSummaryPt}
                {bestCraft.extraReagentsCopper > 0 && (
                  <>
                    {" "}
                    ({t.ttExtraReagents}{" "}
                    <WowMoney copper={bestCraft.extraReagentsCopper} />)
                  </>
                )}
                . {getDemandNote(bestCraft.recipe, locale)}
                {bestCraft.isOutlierBait && (
                  <span className="tt-highlight-danger"> {t.ttOutlierWarn}</span>
                )}
              </div>
            </div>
          </div>
        ) : (
          <div className="tt-diag-row">
            <span>⚒️</span>
            <div style={{ color: "#bfa378" }}>{t.ttNoRecipe}</div>
          </div>
        )}

        {/* Buying on AH + Crafting Breakdown */}
        {bestBuyCraft ? (
          <div className="tt-diag-row" style={{ marginTop: 6 }}>
            <span>🛒</span>
            <div>
              <strong>
                {t.ttBuyAndCraft(
                  bestBuyCraft.professionNamePt,
                  getRecipeName(bestBuyCraft.recipe, locale)
                )}
              </strong>{" "}
              <span className="tt-highlight-good">
                <WowMoney
                  copper={bestBuyCraft.buyAndCraftCopperPerHour}
                  perHour
                />
              </span>
              <div style={{ fontSize: "0.82rem", color: "#cbaf84", marginTop: 2 }}>
                {t.ttBuyCostSummary}{" "}
                <WowMoney copper={bestBuyCraft.fullAhReagentsCopper} /> →{" "}
                {t.buyNetSaleLine}{" "}
                <WowMoney
                  copper={
                    bestBuyCraft.recipe.outputCount *
                    bestBuyCraft.unitNetSaleCopper
                  }
                />{" "}
                ({t.ttProfitPerUnit}{" "}
                <WowMoney
                  copper={bestBuyCraft.ahFlipProfitPerCraft}
                  showPlus
                />
                )
              </div>
            </div>
          </div>
        ) : (
          bestCraft && (
            <div className="tt-diag-row" style={{ marginTop: 6 }}>
              <span>🛒</span>
              <div style={{ fontSize: "0.82rem", color: "#bfa378" }}>
                {t.ttNoBuyFlip}
              </div>
            </div>
          )
        )}
      </div>
    </div>
  );
}
