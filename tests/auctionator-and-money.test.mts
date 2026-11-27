import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import {
  parseAuctionatorDbKey,
  parseAuctionatorFileBytes,
} from "../src/lib/auctionator-parser.ts";
import { decodeCBOR } from "../src/lib/cbor.ts";
import { readLuaQuotedBytes } from "../src/lib/lua-savedvars.ts";
import {
  encodeMoneyToken,
  formatCopperPrice,
  formatRatePerHour,
  splitCopperToCoins,
} from "../src/lib/money.ts";

test("splitCopperToCoins and encodeMoneyToken produce exact Gold, Silver, and Copper coin splits", () => {
  assert.deepEqual(splitCopperToCoins(105564), {
    totalCopper: 105564,
    isNegative: false,
    gold: 10,
    silver: 55,
    copper: 64,
  });
  assert.deepEqual(splitCopperToCoins(6850), {
    totalCopper: 6850,
    isNegative: false,
    gold: 0,
    silver: 68,
    copper: 50,
  });
  assert.equal(encodeMoneyToken(61370, { perHour: true }), "[[MONEY:61370:h]]");
  assert.equal(encodeMoneyToken(520, { showPlus: true }), "[[MONEY:520:u:+]]");
});

test("formatRatePerHour strictly shows Silver/h below 1 Gold and Gold/h at or above 1 Gold", () => {
  // Below 1g (< 10,000 copper) -> MUST be Silver/h ("s/h"), never "0,XXg/h"
  const lowSilver = formatRatePerHour(6850); // 68s 50c/h
  assert.equal(lowSilver.unit, "silver");
  assert.equal(lowSilver.display, "69s/h");
  assert.equal(lowSilver.detailed, "68s 50c/h");

  const tinySilver = formatRatePerHour(850); // 8s 50c/h
  assert.equal(tinySilver.unit, "silver");
  assert.equal(tinySilver.display, "8,5s/h");
  assert.equal(tinySilver.detailed, "8s 50c/h");

  const subSilver = formatRatePerHour(80); // 80c/h -> 0,8s/h
  assert.equal(subSilver.unit, "silver");
  assert.equal(subSilver.display, "0,8s/h");

  const zero = formatRatePerHour(0);
  assert.equal(zero.display, "0s/h");

  // Negative below 1g -> negative Silver/h
  const negSilver = formatRatePerHour(-4500);
  assert.equal(negSilver.unit, "silver");
  assert.equal(negSilver.display, "-45s/h");

  // >= 1g (>= 10,000 copper) -> Gold/h ("g/h")
  const exactGold = formatRatePerHour(10_000);
  assert.equal(exactGold.unit, "gold");
  assert.equal(exactGold.display, "1g/h");

  const midGold = formatRatePerHour(145_000); // 14g 50s/h
  assert.equal(midGold.unit, "gold");
  assert.equal(midGold.display, "14,5g/h");
  assert.equal(midGold.detailed, "14g 50s/h");

  assert.equal(formatCopperPrice(250), "2s 50c");
  assert.equal(formatCopperPrice(12500), "1g 25s");
});

test("readLuaQuotedBytes + decodeCBOR accurately decodes Lua-escaped CBOR binary maps", () => {
  // CBOR map {"2447": {"m": 150}} => 0xA1 (map 1), 0x64 "2447", 0xA1, 0x61 "m", 0x18 0x96 (150)
  // Include a \000 escape test inside another key: {"765": {"m": 256}} => 0x19 0x01 0x00 -> \001\000
  const rawLuaLine = Buffer.from(
    '"\xa2d2447\xa1am\x18\x96c765\xa1am\x19\\001\\000"',
    "latin1"
  );
  const { bytes } = readLuaQuotedBytes(new Uint8Array(rawLuaLine), 1);
  const decoded = decodeCBOR(bytes) as Record<string, { m: number }>;
  assert.equal(decoded["2447"].m, 150);
  assert.equal(decoded["765"].m, 256);
});

test("parseAuctionatorDbKey handles plain item IDs and gear suffix keys", () => {
  assert.equal(parseAuctionatorDbKey("2447"), 2447);
  assert.equal(parseAuctionatorDbKey("gr:15231:15"), 15231);
  assert.equal(parseAuctionatorDbKey("p:8499:1:2"), null);
});

function findLocalAuctionatorPath(): string | null {
  const acctRoot = "C:\\World of Warcraft\\_forever_\\WTF\\Account";
  if (!fs.existsSync(acctRoot)) return null;
  for (const entry of fs.readdirSync(acctRoot, { withFileTypes: true })) {
    if (!entry.isDirectory() || entry.name === "SavedVariables") continue;
    const candidate = path.join(acctRoot, entry.name, "SavedVariables", "Auctionator.lua");
    if (fs.existsSync(candidate)) return candidate;
  }
  return null;
}

test("parseAuctionatorFileBytes decodes real local WoW Forever Auctionator.lua", () => {
  const realPath = findLocalAuctionatorPath();
  if (!realPath) return;

  const buf = fs.readFileSync(realPath);
  const parsed = parseAuctionatorFileBytes(new Uint8Array(buf));

  assert.equal(parsed.realmKey, "PvP Horde");
  assert.ok(
    parsed.totalItemsScanned > 500,
    `Expected >500 scanned items, got ${parsed.totalItemsScanned}`
  );
  assert.ok(Object.keys(parsed.prices).length > 500);
  // Check common profession materials exist in PvP Horde scan (e.g., Copper Ore 2770, Light Leather 2318, Peacebloom 2447, Linen Cloth 2589)
  const foundMats = [2770, 2318, 2447, 2589, 4306].filter(
    (id) => parsed.prices[id]?.marketCopper > 0
  );
  assert.ok(
    foundMats.length >= 3,
    `Expected common materials in AH DB, found IDs: ${foundMats.join(",")}`
  );
});
