"use client";

import React from "react";
import { type Locale, UI_COPY, getProfName } from "@/lib/i18n";
import type { ProfessionVerdict } from "@/lib/profit-engine";
import type { ProfessionId } from "@/types/market";
import { WowIcon } from "./WowIcon";
import { RichTextWithMoney, WowMoney } from "./WowMoney";

interface ProfessionVerdictPanelProps {
  verdicts: ProfessionVerdict[];
  locale: Locale;
  onSelectProfession: (id: ProfessionId) => void;
}

export function ProfessionVerdictPanel({
  verdicts,
  locale,
  onSelectProfession,
}: ProfessionVerdictPanelProps) {
  const t = UI_COPY[locale];

  return (
    <div className="prof-overview-grid">
      {verdicts.map((v, index) => {
        const sealClass =
          v.verdictTier === "excellent"
            ? "verdict-seal-excellent"
            : v.verdictTier === "situational"
            ? "verdict-seal-situational"
            : "verdict-seal-weak";

        const profName = getProfName(v.profession, locale);

        return (
          <div
            key={v.profession.id}
            className="prof-verdict-row"
            onClick={() => onSelectProfession(v.profession.id)}
            title={t.openChapterTitle(profName)}
          >
            <WowIcon
              icon={v.profession.icon}
              alt={profName}
              glow={index < 3 && v.headlineCopperPerHour > 0}
            />
            <div className="slot-body">
              <div className="slot-top-row">
                <span className="slot-title">
                  #{index + 1} · {profName}
                </span>
                <span className={`ink-badge ${sealClass}`}>{v.verdictBadgePt}</span>
              </div>

              <div className="slot-submeta">
                <span>
                  {v.profession.kind === "gathering"
                    ? t.profKindGathering
                    : v.profession.kind === "crafting"
                    ? t.profKindCrafting
                    : t.profKindSecondary}
                </span>
                <span>·</span>
                <span style={{ fontWeight: 700, color: "#261609" }}>
                  {t.peakPrefix} <WowMoney copper={v.headlineCopperPerHour} perHour />
                </span>
              </div>

              <p className="slot-target-line">
                <RichTextWithMoney text={v.analysisTextPt} />
              </p>
            </div>
          </div>
        );
      })}
    </div>
  );
}
