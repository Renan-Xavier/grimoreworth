import type {
  AuctionItemPrice,
  CharacterSnapshot,
  ParsedAuctionatorData,
} from "../types/market.ts";
import { decodeCBOR } from "./cbor.ts";
import { extractAuctionatorRealmBlobs } from "./lua-savedvars.ts";

/**
 * Parses an Auctionator dbKey ("2447", "gr:15231:15", "p:8499:...", etc.)
 * into a numeric WoW itemId, or null if not a standard item/gear entry.
 */
export function parseAuctionatorDbKey(dbKey: string): number | null {
  if (/^\d+$/.test(dbKey)) {
    const id = Number(dbKey);
    return id > 0 ? id : null;
  }
  if (dbKey.startsWith("gr:")) {
    const secondColon = dbKey.indexOf(":", 3);
    const idPart = secondColon === -1 ? dbKey.slice(3) : dbKey.slice(3, secondColon);
    if (/^\d+$/.test(idPart)) {
      const id = Number(idPart);
      return id > 0 ? id : null;
    }
  }
  return null;
}

interface RawCBORPriceNode {
  m?: number;
  h?: Record<string, number>;
  l?: Record<string, number>;
  a?: Record<string, number>;
}

/**
 * Parses raw bytes of an `Auctionator.lua` file into normalized per-item pricing data.
 * If multiple realms exist, selects `preferredRealm` or the realm with the largest dataset.
 */
export function parseAuctionatorFileBytes(
  fileBytes: Uint8Array,
  options?: {
    preferredRealm?: string;
    sourceLabel?: string;
    fileModifiedIso?: string;
    characters?: CharacterSnapshot[];
  }
): ParsedAuctionatorData {
  const { dbVersion, realms, vendorCache } = extractAuctionatorRealmBlobs(fileBytes);
  if (realms.length === 0) {
    throw new Error(
      "Nenhum banco AUCTIONATOR_PRICE_DATABASE válido foi encontrado neste arquivo Auctionator.lua."
    );
  }

  const chosen =
    (options?.preferredRealm &&
      realms.find((r) => r.realmKey === options.preferredRealm)) ||
    realms.reduce((best, cur) =>
      cur.cborBytes.length > best.cborBytes.length ? cur : best
    );

  const decoded = decodeCBOR(chosen.cborBytes) as Record<string, RawCBORPriceNode>;
  const prices: Record<number, AuctionItemPrice> = {};
  let latestScanDay = 0;
  let totalItemsScanned = 0;

  for (const [dbKey, node] of Object.entries(decoded)) {
    if (!node || typeof node !== "object") continue;
    const itemId = parseAuctionatorDbKey(dbKey);
    if (!itemId) continue;

    const marketCopper = typeof node.m === "number" ? Math.round(node.m) : 0;
    if (marketCopper <= 0) continue;

    totalItemsScanned++;

    let itemLastDay = 0;
    let recentHigh = marketCopper;
    let recentLow = marketCopper;
    let availableQty = 0;

    if (node.h && typeof node.h === "object") {
      for (const [dayStr, val] of Object.entries(node.h)) {
        const d = Number(dayStr);
        if (d > itemLastDay) itemLastDay = d;
        if (d > latestScanDay) latestScanDay = d;
        if (typeof val === "number") {
          if (val > recentHigh) recentHigh = Math.round(val);
          if (val < recentLow) recentLow = Math.round(val);
        }
      }
    }

    if (node.l && typeof node.l === "object") {
      for (const [dayStr, val] of Object.entries(node.l)) {
        const d = Number(dayStr);
        if (d > itemLastDay) itemLastDay = d;
        if (typeof val === "number" && val > 0 && val < recentLow) {
          recentLow = Math.round(val);
        }
      }
    }

    if (node.a && typeof node.a === "object") {
      const availOnLast = itemLastDay > 0 ? node.a[String(itemLastDay)] : undefined;
      if (typeof availOnLast === "number") {
        availableQty = availOnLast;
      } else {
        for (const val of Object.values(node.a)) {
          if (typeof val === "number" && val > availableQty) availableQty = val;
        }
      }
    }

    const existing = prices[itemId];
    // For "gr:<itemId>:<suffix>" variants, keep the lowest buyout (base market floor) and sum supply
    if (!existing) {
      prices[itemId] = {
        itemId,
        marketCopper,
        recentLowCopper: recentLow,
        recentHighCopper: recentHigh,
        availableQty,
        lastSeenDay: itemLastDay,
        vendorSellCopper: vendorCache[itemId],
      };
    } else {
      existing.marketCopper = Math.min(existing.marketCopper, marketCopper);
      existing.recentLowCopper = Math.min(existing.recentLowCopper, recentLow);
      existing.recentHighCopper = Math.max(existing.recentHighCopper, recentHigh);
      existing.availableQty += availableQty;
      existing.lastSeenDay = Math.max(existing.lastSeenDay, itemLastDay);
    }
  }

  return {
    realmKey: chosen.realmKey,
    dbVersion,
    totalItemsScanned,
    latestScanDay,
    fileModifiedIso: options?.fileModifiedIso,
    sourceLabel: options?.sourceLabel ?? chosen.realmKey,
    prices,
    characters: options?.characters ?? [],
  };
}

/**
 * Extracts character names & levels from Syndicator.lua (if available locally).
 */
export function parseSyndicatorCharacters(syndicatorText: string): CharacterSnapshot[] {
  const out: CharacterSnapshot[] = [];
  const charBlockIdx = syndicatorText.indexOf('["Characters"] = {');
  if (charBlockIdx === -1) return out;
  const sub = syndicatorText.slice(charBlockIdx);
  // Match character headers like ["CharacterName-Realm"] = {
  const charRe = /\n\["([^"]+-[^"]+)"\]\s*=\s*\{([\s\S]*?)(?=\n\["[^"]+-[^"]+"\]\s*=\s*\{|\n\},\s*\n\["Guilds"\])/g;
  let m: RegExpExecArray | null;
  while ((m = charRe.exec(sub)) !== null) {
    const fullKey = m[1];
    const body = m[2];
    const dashIdx = fullKey.lastIndexOf("-");
    const name = dashIdx !== -1 ? fullKey.slice(0, dashIdx) : fullKey;
    const realm = dashIdx !== -1 ? fullKey.slice(dashIdx + 1) : "Forever";

    // Infer character level from details.level or highest character level seen in itemLinks `:level:spec:`
    let level = 1;
    const lvlDetail = body.match(/\["level"\]\s*=\s*(\d+)/);
    if (lvlDetail) {
      level = Number(lvlDetail[1]);
    } else {
      const linkLvls = body.matchAll(/\|Hitem:\d+::::::::(\d+):/g);
      for (const lm of linkLvls) {
        const l = Number(lm[1]);
        if (l > level && l <= 60) level = l;
      }
    }
    out.push({ name, realm, level });
  }
  out.sort((a, b) => b.level - a.level);
  return out;
}
