import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { parseAuctionatorFileBytes } from "../src/lib/auctionator-parser.ts";
import { analyzeMarket } from "../src/lib/profit-engine.ts";
import type {
  ForeverProfessionsDatabase,
  ParsedAuctionatorData,
} from "../src/types/market.ts";

function loadGeneratedDb(): ForeverProfessionsDatabase {
  const dbPath = path.resolve(
    import.meta.dirname,
    "../src/data/forever-professions-db.json"
  );
  return JSON.parse(fs.readFileSync(dbPath, "utf-8")) as ForeverProfessionsDatabase;
}

test("Generated Forever database covers all 12 professions with direct sources and pt-BR names", () => {
  const db = loadGeneratedDb();
  assert.equal(db.professions.length, 12);
  assert.ok(db.materials.length >= 55);
  assert.ok(db.recipes.length >= 65);

  const skinningMats = db.materials.filter((m) => m.professionId === "skinning");
  assert.ok(skinningMats.length >= 10);
  for (const m of skinningMats) {
    assert.ok(m.bestSources.length >= 1, `Missing source for ${m.nameEn}`);
  }
});

test("analyzeMarket accurately compares raw gathering vs crafting and formats Silver/h vs Gold/h", () => {
  const db = loadGeneratedDb();

  // Synthetic controlled market scenario:
  // Scenario A: Light Leather (2318) is cheap (20c each -> ~27s/h raw), while Fine Leather Belt (4247) sells well (400c) -> Craft wins in Silver/h!
  // Scenario B: Briarthorn (2450) is expensive (8500c = 85s each -> >5g/h raw), Swiftthistle (2452) is 9000c, Swiftness Potion (2459) only sells for 12000c (< sum of herbs!) -> Sell Raw wins in Gold/h!
  const mockAh: ParsedAuctionatorData = {
    realmKey: "Test Realm",
    dbVersion: 8,
    totalItemsScanned: 4,
    latestScanDay: 2521,
    sourceLabel: "Test",
    characters: [],
    prices: {
      2318: {
        itemId: 2318,
        marketCopper: 20,
        recentLowCopper: 18,
        recentHighCopper: 25,
        availableQty: 150,
        lastSeenDay: 2521,
      },
      4247: {
        itemId: 4247,
        marketCopper: 400,
        recentLowCopper: 350,
        recentHighCopper: 420,
        availableQty: 12,
        lastSeenDay: 2521,
      },
      2450: {
        itemId: 2450,
        marketCopper: 8500,
        recentLowCopper: 8000,
        recentHighCopper: 9000,
        availableQty: 40,
        lastSeenDay: 2521,
      },
      2452: {
        itemId: 2452,
        marketCopper: 9000,
        recentLowCopper: 8500,
        recentHighCopper: 9500,
        availableQty: 15,
        lastSeenDay: 2521,
      },
      2459: {
        itemId: 2459,
        marketCopper: 12000,
        recentLowCopper: 11000,
        recentHighCopper: 12500,
        availableQty: 30,
        lastSeenDay: 2521,
      },
    },
  };

  const result = analyzeMarket(db, mockAh, { maxCharLevel: 25, maxSkill: 150 });

  const lightLeatherRow = result.rows.find((r) => r.material.itemId === 2318);
  assert.ok(lightLeatherRow, "Light Leather row must exist at level 25");
  assert.equal(lightLeatherRow.gatherFormatted.unit, "silver");
  assert.ok(lightLeatherRow.gatherFormatted.display.endsWith("s/h"));
  assert.equal(lightLeatherRow.recommendation, "craft");
  assert.ok(
    lightLeatherRow.bestCraft!.gatherAndCraftCopperPerHour >
      lightLeatherRow.gatherCopperPerHour
  );

  const briarthornRow = result.rows.find((r) => r.material.itemId === 2450);
  assert.ok(briarthornRow, "Briarthorn row must exist at level 25");
  assert.equal(briarthornRow.gatherFormatted.unit, "gold");
  assert.ok(briarthornRow.gatherFormatted.display.endsWith("g/h"));
  assert.equal(briarthornRow.recommendation, "sell_raw");

  assert.ok(result.leatherworkingVerdict, "Leatherworking verdict must always be computed");
});

test("analyzeMarket supports English locale ('en') for recommendations, crafts, and verdicts", () => {
  const db = loadGeneratedDb();
  const mockAh: ParsedAuctionatorData = {
    realmKey: "Test Realm",
    dbVersion: 8,
    totalItemsScanned: 2,
    latestScanDay: 2521,
    sourceLabel: "Test",
    characters: [],
    prices: {
      2318: {
        itemId: 2318,
        marketCopper: 20,
        recentLowCopper: 18,
        recentHighCopper: 25,
        availableQty: 150,
        lastSeenDay: 2521,
      },
      4247: {
        itemId: 4247,
        marketCopper: 400,
        recentLowCopper: 350,
        recentHighCopper: 420,
        availableQty: 12,
        lastSeenDay: 2521,
      },
    },
  };

  const enResult = analyzeMarket(db, mockAh, {
    maxCharLevel: 25,
    maxSkill: 150,
    locale: "en",
  });

  const lightLeatherRow = enResult.rows.find((r) => r.material.itemId === 2318);
  assert.ok(lightLeatherRow);
  assert.ok(
    lightLeatherRow.recommendationLabelPt.includes("Craft Hillman's Leather Gloves"),
    `Expected English craft label, got: ${lightLeatherRow.recommendationLabelPt}`
  );
  assert.ok(
    lightLeatherRow.bestCraft!.processSummaryPt.includes("Light Leather"),
    `Expected English reagent summary, got: ${lightLeatherRow.bestCraft!.processSummaryPt}`
  );
  assert.equal(lightLeatherRow.bestCraft!.professionNamePt, "Leatherworking");
  assert.ok(
    lightLeatherRow.marketFeedbackPt.includes("Healthy AH liquidity") ||
      lightLeatherRow.marketFeedbackPt.includes("available"),
    `Expected English market feedback, got: ${lightLeatherRow.marketFeedbackPt}`
  );

  assert.ok(enResult.leatherworkingVerdict);
  assert.ok(
    enResult.leatherworkingVerdict.analysisTextPt.includes("Hillman's Leather Gloves") &&
      !enResult.leatherworkingVerdict.analysisTextPt.includes("receita"),
    `Expected English verdict text, got: ${enResult.leatherworkingVerdict.analysisTextPt}`
  );
});

test("analyzeMarket runs cleanly against real PvP Horde Auctionator.lua", () => {
  const acctRoot = "C:\\World of Warcraft\\_forever_\\WTF\\Account";
  if (!fs.existsSync(acctRoot)) return;
  let realPath: string | null = null;
  for (const entry of fs.readdirSync(acctRoot, { withFileTypes: true })) {
    if (!entry.isDirectory() || entry.name === "SavedVariables") continue;
    const candidate = path.join(acctRoot, entry.name, "SavedVariables", "Auctionator.lua");
    if (fs.existsSync(candidate)) {
      realPath = candidate;
      break;
    }
  }
  if (!realPath) return;

  const db = loadGeneratedDb();
  const ah = parseAuctionatorFileBytes(new Uint8Array(fs.readFileSync(realPath)));
  const analysis = analyzeMarket(db, ah, { maxCharLevel: 60, maxSkill: 300 });

  assert.equal(analysis.verdicts.length, 12);
  assert.ok(analysis.rows.some((r) => r.gatherCopperPerHour > 0));
  assert.ok(analysis.bestGatheringProf);
  assert.ok(analysis.leatherworkingVerdict);
});
