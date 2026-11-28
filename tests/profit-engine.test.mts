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

test("analyzeMarket supports Lv 30-50 bracket filter (minCharLevel) and Buying + Craft (bestBuyCraft) mode", () => {
  const db = loadGeneratedDb();

  // Verify every single profession has Lv 30-50 materials or recipes in the expanded DB
  for (const prof of db.professions) {
    const has3050Mat = db.materials.some(
      (m) =>
        (m.professionId === prof.id || m.usedByProfessions.includes(prof.id)) &&
        m.recommendedCharLevel >= 28 &&
        m.recommendedCharLevel <= 50
    );
    const has3050Rec = db.recipes.some(
      (r) =>
        r.professionId === prof.id &&
        r.requiredSkill >= 130 &&
        r.requiredSkill <= 260
    );
    assert.ok(
      has3050Mat || has3050Rec,
      `Profession ${prof.id} must have Lv 30-50 options`
    );
  }

  // Mock AH where Thick Leather (4304) costs 400c each (5x = 2000c + 2x Silken Thread 1000c = 3000c cost),
  // while Nightscape Headband (8176) vendors for ~9164c -> Buying + Craft yields > +6000c profit per craft!
  const mockAh: ParsedAuctionatorData = {
    realmKey: "Test Realm",
    dbVersion: 8,
    totalItemsScanned: 3,
    latestScanDay: 2521,
    sourceLabel: "Test",
    characters: [],
    prices: {
      2447: {
        itemId: 2447, // Peacebloom (Lv 5 - should be excluded by minCharLevel: 30)
        marketCopper: 500,
        recentLowCopper: 400,
        recentHighCopper: 600,
        availableQty: 100,
        lastSeenDay: 2521,
      },
      4304: {
        itemId: 4304, // Thick Leather (Lv 43)
        marketCopper: 400,
        recentLowCopper: 380,
        recentHighCopper: 450,
        availableQty: 200,
        lastSeenDay: 2521,
      },
      8176: {
        itemId: 8176, // Nightscape Headband
        marketCopper: 12000,
        recentLowCopper: 11000,
        recentHighCopper: 13000,
        availableQty: 8,
        lastSeenDay: 2521,
      },
    },
  };

  const res3050 = analyzeMarket(db, mockAh, {
    minCharLevel: 30,
    maxCharLevel: 50,
    maxSkill: 260,
  } as never);

  // Peacebloom (Lv 5) and Black Lotus (Lv 58) must be excluded in 30-50 bracket
  assert.equal(
    res3050.rows.some((r) => r.material.itemId === 2447),
    false,
    "Peacebloom (Lv 5) must be excluded when minCharLevel is 30"
  );
  assert.equal(
    res3050.rows.some((r) => r.material.itemId === 13468),
    false,
    "Black Lotus (Lv 58) must be excluded when maxCharLevel is 50"
  );
  assert.ok(
    res3050.rows.length >= 45,
    `Expected at least 45 direct Lv 30-50 farm options, got ${res3050.rows.length}`
  );

  const thickRow = res3050.rows.find((r) => r.material.itemId === 4304) as unknown as {
    bestBuyCraft: {
      ahFlipProfitPerCraft: number;
      buyAndCraftCopperPerHour: number;
      fullAhReagentsCopper: number;
    } | null;
  };
  assert.ok(thickRow, "Thick Leather must be included in Lv 30-50");
  assert.ok(thickRow.bestBuyCraft, "bestBuyCraft must be populated when AH buy+craft is profitable");
  assert.ok(thickRow.bestBuyCraft.fullAhReagentsCopper > 0);
  assert.ok(thickRow.bestBuyCraft.ahFlipProfitPerCraft > 5000);
  assert.ok(thickRow.bestBuyCraft.buyAndCraftCopperPerHour > 50000);
});
