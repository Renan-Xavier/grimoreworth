import {
  parseAuctionatorFileBytes,
  parseSyndicatorCharacters,
} from "./auctionator-parser";
import type { CharacterSnapshot, ParsedAuctionatorData } from "@/types/market";

export interface LocalWowProbeInfo {
  available: boolean;
  auctionatorPath?: string;
  accountName?: string;
  fileModifiedIso?: string;
}

/**
 * Probes whether a local WoW Forever Auctionator.lua is reachable either through:
 * 1) `Grimoreworth.exe` native endpoints (`/api/local-wow-info`), or
 * 2) Next.js dev/prod server (`/api/sync-wow?mode=info`).
 */
export async function probeLocalWow(): Promise<LocalWowProbeInfo> {
  try {
    const exeRes = await fetch("/api/local-wow-info", { cache: "no-store" });
    if (exeRes.ok) {
      const info = await exeRes.json();
      if (info && info.found) {
        return {
          available: true,
          auctionatorPath: info.auctionatorPath,
          accountName: info.accountName,
          fileModifiedIso: info.modifiedIso,
        };
      }
    }
  } catch {
    // Fallback to Next.js API route
  }

  try {
    const nextRes = await fetch("/api/sync-wow?mode=info", { cache: "no-store" });
    if (nextRes.ok) {
      const info = await nextRes.json();
      if (info && info.ok && info.localAvailable) {
        return {
          available: true,
          auctionatorPath: info.auctionatorPath,
          accountName: info.accountName,
          fileModifiedIso: info.fileModifiedIso,
        };
      }
    }
  } catch {
    // Offline / static hosting
  }

  return { available: false };
}

/**
 * Loads and parses the local WoW Forever Auctionator.lua (+ optional Syndicator.lua)
 * from either `Grimoreworth.exe` raw endpoints or Next.js `/api/sync-wow`.
 */
export async function fetchLocalWowAuctionator(): Promise<{
  parsed: ParsedAuctionatorData;
  auctionatorPath?: string;
} | null> {
  // 1. Try Grimoreworth.exe native binary endpoint first
  try {
    const infoRes = await fetch("/api/local-wow-info", { cache: "no-store" });
    if (infoRes.ok) {
      const info = await infoRes.json();
      if (info && info.found) {
        const rawRes = await fetch("/api/local-wow-auctionator", {
          cache: "no-store",
        });
        if (rawRes.ok) {
          const buf = await rawRes.arrayBuffer();
          let characters: CharacterSnapshot[] = [];
          if (info.hasSyndicator) {
            try {
              const synRes = await fetch("/api/local-wow-syndicator", {
                cache: "no-store",
              });
              if (synRes.ok) {
                const synText = await synRes.text();
                characters = parseSyndicatorCharacters(synText);
              }
            } catch {
              // Optional character detection
            }
          }
          const parsed = parseAuctionatorFileBytes(new Uint8Array(buf), {
            fileModifiedIso: info.modifiedIso,
            sourceLabel: `WoW Forever (${info.accountName || "Local"})`,
            characters,
          });
          return { parsed, auctionatorPath: info.auctionatorPath };
        }
      }
    }
  } catch {
    // Fallback to Next.js server endpoint
  }

  // 2. Try Next.js server endpoint
  try {
    const res = await fetch("/api/sync-wow", { cache: "no-store" });
    if (res.ok) {
      const json = await res.json();
      if (json && json.ok && json.data) {
        return {
          parsed: json.data as ParsedAuctionatorData,
          auctionatorPath: json.auctionatorPath,
        };
      }
    }
  } catch {
    // Unavailable
  }

  return null;
}
