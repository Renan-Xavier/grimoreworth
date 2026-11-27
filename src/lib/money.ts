export interface FormattedHourlyRate {
  copperPerHour: number;
  unit: "gold" | "silver" | "copper";
  /** Primary display text obeying the strict rule: < 1g/h -> Silver/h, >= 1g/h -> Gold/h */
  display: string;
  /** Detailed breakdown e.g. "14g 50s/h" or "68s 20c/h" */
  detailed: string;
  isPositive: boolean;
}

export interface CoinBreakdown {
  totalCopper: number;
  isNegative: boolean;
  gold: number;
  silver: number;
  copper: number;
}

/**
 * Splits a copper integer into exact WoW Gold, Silver, and Copper coin counts.
 */
export function splitCopperToCoins(copper: number): CoinBreakdown {
  const rounded = Math.round(copper || 0);
  const isNegative = rounded < 0;
  const abs = Math.abs(rounded);
  const gold = Math.floor(abs / 10_000);
  const silver = Math.floor((abs % 10_000) / 100);
  const copperRem = abs % 100;

  return {
    totalCopper: rounded,
    isNegative,
    gold,
    silver,
    copper: copperRem,
  };
}

/**
 * Encodes an inline money marker `[[MONEY:<copper>:<h|u>:<+|none>]]` so UI prose
 * can render authentic Gold/Silver/Copper coin icons inline.
 */
export function encodeMoneyToken(
  copper: number,
  options?: { perHour?: boolean; showPlus?: boolean }
): string {
  const rounded = Math.round(copper || 0);
  const mode = options?.perHour ? "h" : "u";
  const plus = options?.showPlus ? ":+" : "";
  return `[[MONEY:${rounded}:${mode}${plus}]]`;
}

/**
 * Formats an hourly copper value strictly following the user's rule:
 * - If |value| >= 10,000 copper (1 Gold), display in Gold/hour (e.g. "12,4g/h" / "12g 40s/h")
 * - If |value| < 10,000 copper (< 1 Gold), display in Silver/hour (e.g. "68,5s/h" / "68s 50c/h")
 */
export function formatRatePerHour(copperPerHour: number): FormattedHourlyRate {
  const rounded = Math.round(copperPerHour);
  const sign = rounded < 0 ? "-" : "";
  const abs = Math.abs(rounded);

  if (abs >= 10_000) {
    const goldFloat = abs / 10_000;
    const wholeGold = Math.floor(abs / 10_000);
    const remSilver = Math.floor((abs % 10_000) / 100);
    const formattedGold =
      goldFloat >= 100
        ? `${Math.round(goldFloat)}`
        : goldFloat.toFixed(1).replace(".", ",").replace(/,0$/, "");
    return {
      copperPerHour: rounded,
      unit: "gold",
      display: `${sign}${formattedGold}g/h`,
      detailed: remSilver > 0 ? `${sign}${wholeGold}g ${remSilver}s/h` : `${sign}${wholeGold}g/h`,
      isPositive: rounded > 0,
    };
  }

  // Strictly Silver per hour when below 1 Gold (< 10,000 copper)
  const silverFloat = abs / 100;
  const wholeSilver = Math.floor(abs / 100);
  const remCopper = abs % 100;

  if (abs === 0) {
    return {
      copperPerHour: 0,
      unit: "silver",
      display: "0s/h",
      detailed: "0s/h",
      isPositive: false,
    };
  }

  const formattedSilver =
    wholeSilver >= 10
      ? `${Math.round(silverFloat)}`
      : silverFloat.toFixed(1).replace(".", ",").replace(/,0$/, "");

  return {
    copperPerHour: rounded,
    unit: "silver",
    display: `${sign}${formattedSilver}s/h`,
    detailed:
      wholeSilver > 0
        ? remCopper > 0
          ? `${sign}${wholeSilver}s ${remCopper}c/h`
          : `${sign}${wholeSilver}s/h`
        : `${sign}${formattedSilver}s/h (${remCopper}c/h)`,
    isPositive: rounded > 0,
  };
}

/**
 * Formats a unit item price (not hourly) cleanly into Gold / Silver / Copper.
 */
export function formatCopperPrice(copper: number | undefined | null): string {
  if (copper === undefined || copper === null || Number.isNaN(copper)) {
    return "Sem preço";
  }
  const rounded = Math.round(copper);
  const sign = rounded < 0 ? "-" : "";
  const abs = Math.abs(rounded);

  if (abs >= 10_000) {
    const g = Math.floor(abs / 10_000);
    const s = Math.floor((abs % 10_000) / 100);
    return s > 0 ? `${sign}${g}g ${s}s` : `${sign}${g}g`;
  }
  if (abs >= 100) {
    const s = Math.floor(abs / 100);
    const c = abs % 100;
    return c > 0 ? `${sign}${s}s ${c}c` : `${sign}${s}s`;
  }
  return `${sign}${abs}c`;
}
