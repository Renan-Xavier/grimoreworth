import fs from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";

import {
  parseAuctionatorFileBytes,
  parseSyndicatorCharacters,
} from "@/lib/auctionator-parser";
import type { CharacterSnapshot } from "@/types/market";

export const dynamic = "force-dynamic";

const DEFAULT_WOW_ROOT = "C:\\World of Warcraft\\_forever_";

function discoverSavedVariablesDirs(wowRoot: string): string[] {
  const accountRoot = path.join(wowRoot, "WTF", "Account");
  if (!fs.existsSync(accountRoot)) return [];
  const dirs: string[] = [];
  for (const entry of fs.readdirSync(accountRoot, { withFileTypes: true })) {
    if (!entry.isDirectory() || entry.name === "SavedVariables") continue;
    const svDir = path.join(accountRoot, entry.name, "SavedVariables");
    if (fs.existsSync(path.join(svDir, "Auctionator.lua"))) {
      dirs.push(svDir);
    }
  }
  return dirs;
}

export async function GET(request: Request) {
  try {
    const url = new URL(request.url);
    const mode = url.searchParams.get("mode");
    const wowRoot = process.env.WOW_FOREVER_PATH || DEFAULT_WOW_ROOT;
    const svDirs = discoverSavedVariablesDirs(wowRoot);

    if (svDirs.length === 0) {
      return NextResponse.json(
        {
          ok: false,
          localAvailable: false,
          message:
            "Pasta SavedVariables do WoW Forever não encontrada localmente. Envie seu arquivo Auctionator.lua manualmente.",
        },
        { status: 404 }
      );
    }

    // Pick the most recently modified Auctionator.lua across accounts
    let bestAuctionatorPath = path.join(svDirs[0], "Auctionator.lua");
    let bestMtime = fs.statSync(bestAuctionatorPath).mtimeMs;
    let bestSvDir = svDirs[0];

    for (const dir of svDirs.slice(1)) {
      const candidate = path.join(dir, "Auctionator.lua");
      const mtime = fs.statSync(candidate).mtimeMs;
      if (mtime > bestMtime) {
        bestMtime = mtime;
        bestAuctionatorPath = candidate;
        bestSvDir = dir;
      }
    }

    const accountName = path.basename(path.dirname(bestSvDir));
    const stat = fs.statSync(bestAuctionatorPath);

    if (mode === "info") {
      return NextResponse.json({
        ok: true,
        localAvailable: true,
        auctionatorPath: bestAuctionatorPath,
        accountName,
        fileModifiedIso: stat.mtime.toISOString(),
      });
    }

    let characters: CharacterSnapshot[] = [];
    const syndicatorPath = path.join(bestSvDir, "Syndicator.lua");
    if (fs.existsSync(syndicatorPath)) {
      const synText = fs.readFileSync(syndicatorPath, "utf-8");
      characters = parseSyndicatorCharacters(synText);
    }

    const rawBytes = fs.readFileSync(bestAuctionatorPath);

    const parsed = parseAuctionatorFileBytes(new Uint8Array(rawBytes), {
      fileModifiedIso: stat.mtime.toISOString(),
      sourceLabel: `WoW Forever Local (${accountName})`,
      characters,
    });

    return NextResponse.json({
      ok: true,
      localAvailable: true,
      auctionatorPath: bestAuctionatorPath,
      data: parsed,
    });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Erro ao ler Auctionator.lua";
    return NextResponse.json(
      { ok: false, localAvailable: false, message: msg },
      { status: 500 }
    );
  }
}
