"use client";

import React from "react";
import { splitCopperToCoins } from "@/lib/money";

/**
 * Tilted 3D beveled WoW coin SVGs modeled directly after WoW's MoneyFrame
 * (`10 [Gold] 55 [Silver] 64 [Copper]`).
 */
export function GoldCoinSvg() {
  return (
    <svg
      className="wow-coin-svg"
      viewBox="0 0 16 16"
      width="13"
      height="13"
      aria-label="ouro"
    >
      <defs>
        <radialGradient id="wowGoldFace" cx="35%" cy="30%" r="70%">
          <stop offset="0%" stopColor="#fff7ad" />
          <stop offset="45%" stopColor="#f4c430" />
          <stop offset="85%" stopColor="#c8870a" />
          <stop offset="100%" stopColor="#8f5b04" />
        </radialGradient>
      </defs>
      {/* 3D coin rim / thickness */}
      <ellipse
        cx="8.6"
        cy="8.9"
        rx="6.1"
        ry="5.4"
        transform="rotate(-22 8.6 8.9)"
        fill="#6b4203"
        stroke="#1c1004"
        strokeWidth="1"
      />
      {/* Top tilted coin face */}
      <ellipse
        cx="7.6"
        cy="7.5"
        rx="6.1"
        ry="5.3"
        transform="rotate(-22 7.6 7.5)"
        fill="url(#wowGoldFace)"
        stroke="#2b1905"
        strokeWidth="0.9"
      />
      {/* Inner embossed bevel */}
      <ellipse
        cx="7.6"
        cy="7.5"
        rx="4.2"
        ry="3.5"
        transform="rotate(-22 7.6 7.5)"
        fill="none"
        stroke="#ffe985"
        strokeOpacity="0.65"
        strokeWidth="0.7"
      />
    </svg>
  );
}

export function SilverCoinSvg() {
  return (
    <svg
      className="wow-coin-svg"
      viewBox="0 0 16 16"
      width="13"
      height="13"
      aria-label="prata"
    >
      <defs>
        <radialGradient id="wowSilverFace" cx="35%" cy="30%" r="70%">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="48%" stopColor="#cfd6de" />
          <stop offset="85%" stopColor="#89929c" />
          <stop offset="100%" stopColor="#5b636b" />
        </radialGradient>
      </defs>
      <ellipse
        cx="8.6"
        cy="8.9"
        rx="6.1"
        ry="5.4"
        transform="rotate(-22 8.6 8.9)"
        fill="#454b52"
        stroke="#181b1f"
        strokeWidth="1"
      />
      <ellipse
        cx="7.6"
        cy="7.5"
        rx="6.1"
        ry="5.3"
        transform="rotate(-22 7.6 7.5)"
        fill="url(#wowSilverFace)"
        stroke="#22262b"
        strokeWidth="0.9"
      />
      <ellipse
        cx="7.6"
        cy="7.5"
        rx="4.2"
        ry="3.5"
        transform="rotate(-22 7.6 7.5)"
        fill="none"
        stroke="#f4f7fa"
        strokeOpacity="0.7"
        strokeWidth="0.7"
      />
    </svg>
  );
}

export function CopperCoinSvg() {
  return (
    <svg
      className="wow-coin-svg"
      viewBox="0 0 16 16"
      width="13"
      height="13"
      aria-label="cobre"
    >
      <defs>
        <radialGradient id="wowCopperFace" cx="35%" cy="30%" r="70%">
          <stop offset="0%" stopColor="#ffd3b5" />
          <stop offset="48%" stopColor="#d97b45" />
          <stop offset="85%" stopColor="#9c461b" />
          <stop offset="100%" stopColor="#692a0c" />
        </radialGradient>
      </defs>
      <ellipse
        cx="8.6"
        cy="8.9"
        rx="6.1"
        ry="5.4"
        transform="rotate(-22 8.6 8.9)"
        fill="#542109"
        stroke="#1c0c04"
        strokeWidth="1"
      />
      <ellipse
        cx="7.6"
        cy="7.5"
        rx="6.1"
        ry="5.3"
        transform="rotate(-22 7.6 7.5)"
        fill="url(#wowCopperFace)"
        stroke="#2b1206"
        strokeWidth="0.9"
      />
      <ellipse
        cx="7.6"
        cy="7.5"
        rx="4.2"
        ry="3.5"
        transform="rotate(-22 7.6 7.5)"
        fill="none"
        stroke="#ffc199"
        strokeOpacity="0.6"
        strokeWidth="0.7"
      />
    </svg>
  );
}

interface WowMoneyProps {
  copper: number;
  perHour?: boolean;
  showPlus?: boolean;
  className?: string;
}

/**
 * Renders an exact copper amount in WoW's classic `10 [Gold] 55 [Silver] 64 [Copper]` style:
 * - >= 1 Gold: shows Gold + Silver + Copper coins
 * - < 1 Gold and >= 1 Silver: starts at Silver + Copper coins (never shows 0 Gold)
 * - < 1 Silver: shows Copper coin (or `0 [Silver] 0 [Copper]` when 0 and perHour)
 */
export function WowMoney({
  copper,
  perHour = false,
  showPlus = false,
  className = "",
}: WowMoneyProps) {
  const { totalCopper, isNegative, gold, silver, copper: cop } =
    splitCopperToCoins(copper);

  const prefix = isNegative ? "-" : showPlus && totalCopper > 0 ? "+" : "";

  if (totalCopper === 0) {
    return (
      <span className={`wow-money ${className}`}>
        <span className="wow-money-part">
          <span>0</span>
          <SilverCoinSvg />
        </span>
        {perHour && <span className="wow-money-suffix">/h</span>}
      </span>
    );
  }

  return (
    <span className={`wow-money ${className}`}>
      {prefix && <span className="wow-money-sign">{prefix}</span>}

      {gold > 0 && (
        <span className="wow-money-part">
          <span>{gold.toLocaleString("pt-BR")}</span>
          <GoldCoinSvg />
        </span>
      )}

      {(gold > 0 || silver > 0) && (
        <span className="wow-money-part">
          <span>{gold > 0 ? String(silver).padStart(2, "0") : silver}</span>
          <SilverCoinSvg />
        </span>
      )}

      <span className="wow-money-part">
        <span>
          {gold > 0 || silver > 0 ? String(cop).padStart(2, "0") : cop}
        </span>
        <CopperCoinSvg />
      </span>

      {perHour && <span className="wow-money-suffix">/h</span>}
    </span>
  );
}

const MONEY_TOKEN_RE = /\[\[MONEY:(-?\d+):(h|u)(:\+)?\]\]/g;

/**
 * Renders prose text containing `[[MONEY:copper:h|u:+]]` tokens with inline `<WowMoney />` coin icons.
 */
export function RichTextWithMoney({ text }: { text: string }) {
  const parts: React.ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  MONEY_TOKEN_RE.lastIndex = 0;

  while ((match = MONEY_TOKEN_RE.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }
    const copperVal = Number(match[1]);
    const isPerHour = match[2] === "h";
    const showPlus = match[3] === ":+";
    parts.push(
      <WowMoney
        key={`${match.index}-${copperVal}`}
        copper={copperVal}
        perHour={isPerHour}
        showPlus={showPlus}
      />
    );
    lastIndex = match.index + match[0].length;
  }

  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }

  return <>{parts}</>;
}
