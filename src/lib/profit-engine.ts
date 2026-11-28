import type {
  CraftRecipeEntry,
  ForeverProfessionsDatabase,
  GatherSourceTarget,
  MaterialEntry,
  ParsedAuctionatorData,
  ProfessionId,
  ProfessionMeta,
} from "../types/market.ts";
import {
  type Locale,
  getMaterialName,
  getProfName,
  getRecipeName,
  getSourceName,
  getZoneName,
} from "./i18n.ts";
import {
  type FormattedHourlyRate,
  encodeMoneyToken,
  formatRatePerHour,
} from "./money.ts";

export type SellChannel = "ah" | "vendor" | "no_data";

export interface EvaluatedCraftOption {
  recipe: CraftRecipeEntry;
  professionNamePt: string;
  unitGrossPrice: number;
  unitNetSaleCopper: number;
  sellChannel: SellChannel;
  extraReagentsCopper: number;
  fullAhReagentsCopper: number;
  canBuyAllReagents: boolean;
  missingReagentPrice: boolean;
  netProfitOverRawPerCraft: number;
  /** Hourly return if you gather the base material for 1h and craft this recipe */
  gatherAndCraftCopperPerHour: number;
  gatherAndCraftFormatted: FormattedHourlyRate;
  /** Pure AH flip profit per craft if buying all mats from AH/vendor */
  ahFlipProfitPerCraft: number;
  /** Realistic hourly profit when buying all reagents on AH/NPC + crafting */
  buyAndCraftCopperPerHour: number;
  buyAndCraftFormatted: FormattedHourlyRate;
  isOutlierBait: boolean;
  availableOnAh: number;
  processSummaryPt: string;
}

export interface EvaluatedMaterialRow {
  material: MaterialEntry;
  professionMeta: ProfessionMeta;
  activeSource: GatherSourceTarget | null;
  unitsPerHour: number;
  unitGrossPrice: number;
  unitNetSaleCopper: number;
  sellChannel: SellChannel;
  availableOnAh: number;
  gatherCopperPerHour: number;
  gatherFormatted: FormattedHourlyRate;
  bestCraft: EvaluatedCraftOption | null;
  bestBuyCraft: EvaluatedCraftOption | null;
  allCrafts: EvaluatedCraftOption[];
  recommendation: "craft" | "sell_raw" | "vendor_raw" | "no_price";
  recommendationLabelPt: string;
  advantagePercent: number;
  bestOverallCopperPerHour: number;
  bestOverallFormatted: FormattedHourlyRate;
  /** Dynamic market feedback combining spawn rarity, route quality, and live AH supply */
  marketFeedbackPt: string;
  effectiveCompetition: "low" | "medium" | "high" | "extreme";
}

export interface ProfessionVerdict {
  profession: ProfessionMeta;
  verdictTier: "excellent" | "situational" | "weak";
  verdictBadgePt: string;
  headlineCopperPerHour: number;
  headlineFormatted: FormattedHourlyRate;
  profitableRecipesCount: number;
  totalRecipesEvaluated: number;
  topMaterialRow: EvaluatedMaterialRow | null;
  topCraftOption: EvaluatedCraftOption | null;
  analysisTextPt: string;
}

export interface MarketFilterOptions {
  minCharLevel?: number;
  maxCharLevel?: number;
  maxSkill?: number;
  professionFilter?: ProfessionId | "all";
  searchQuery?: string;
  onlyDirectProfitable?: boolean;
  locale?: Locale;
}

export interface MarketAnalysisResult {
  rows: EvaluatedMaterialRow[];
  verdicts: ProfessionVerdict[];
  bestGatheringProf: ProfessionVerdict | null;
  bestCraftingProf: ProfessionVerdict | null;
  leatherworkingVerdict: ProfessionVerdict | null;
}

function getNetItemSale(
  itemId: number,
  fallbackVendorCopper: number,
  auctionData: ParsedAuctionatorData | null
): {
  grossCopper: number;
  netCopper: number;
  channel: SellChannel;
  availableQty: number;
} {
  const entry = auctionData?.prices[itemId];
  const ahGross = entry?.marketCopper ?? 0;
  const ahNet = ahGross > 0 ? Math.floor(ahGross * 0.95) : 0;
  const vendor = Math.max(fallbackVendorCopper || 0, entry?.vendorSellCopper ?? 0);
  const availableQty = entry?.availableQty ?? 0;

  if (vendor > 0 && vendor >= ahNet) {
    return {
      grossCopper: vendor,
      netCopper: vendor,
      channel: "vendor",
      availableQty,
    };
  }
  if (ahNet > 0) {
    return {
      grossCopper: ahGross,
      netCopper: ahNet,
      channel: "ah",
      availableQty,
    };
  }
  return {
    grossCopper: 0,
    netCopper: 0,
    channel: "no_data",
    availableQty: 0,
  };
}

function pickBestSourceForLevel(
  sources: GatherSourceTarget[],
  maxCharLevel: number,
  minCharLevel = 1
): GatherSourceTarget | null {
  if (sources.length === 0) return null;
  const inBracket = sources.filter(
    (s) =>
      s.minLevel <= maxCharLevel + 2 &&
      (minCharLevel <= 1 || s.maxLevel >= minCharLevel - 3)
  );
  const doable =
    inBracket.length > 0
      ? inBracket
      : sources.filter((s) => s.minLevel <= maxCharLevel + 2);
  const pool = doable.length > 0 ? doable : sources;
  return [...pool].sort(
    (a, b) => b.actionsPerHour * b.yieldPerAction - a.actionsPerHour * a.yieldPerAction
  )[0];
}

export function analyzeMarket(
  db: ForeverProfessionsDatabase,
  auctionData: ParsedAuctionatorData | null,
  filters: MarketFilterOptions = {}
): MarketAnalysisResult {
  const locale: Locale = filters.locale ?? "pt";
  const isEn = locale === "en";
  const minLvl = filters.minCharLevel ?? 1;
  const maxLvl = filters.maxCharLevel ?? 60;
  const maxSkill = filters.maxSkill ?? 300;
  const profById = new Map<ProfessionId, ProfessionMeta>(
    db.professions.map((p) => [p.id, p])
  );
  const matById = new Map<number, MaterialEntry>(
    db.materials.map((m) => [m.itemId, m])
  );

  // Index recipes by reagent itemId
  const recipesByReagent = new Map<number, CraftRecipeEntry[]>();
  for (const recipe of db.recipes) {
    for (const rg of recipe.reagents) {
      const list = recipesByReagent.get(rg.itemId) ?? [];
      list.push(recipe);
      recipesByReagent.set(rg.itemId, list);
    }
  }

  const allEvaluatedRows: EvaluatedMaterialRow[] = [];

  for (const mat of db.materials) {
    const upperLvlCap = maxLvl < 60 ? maxLvl : 60;
    if (
      (minLvl > 1 && mat.recommendedCharLevel < minLvl - 2) ||
      mat.recommendedCharLevel > upperLvlCap ||
      mat.requiredSkill > maxSkill
    ) {
      continue;
    }

    const profMeta = profById.get(mat.professionId)!;
    const activeSource = pickBestSourceForLevel(mat.bestSources, maxLvl, minLvl);
    const unitsPerHour = activeSource
      ? Math.round(activeSource.actionsPerHour * activeSource.yieldPerAction * 10) / 10
      : 0;

    const rawSale = getNetItemSale(mat.itemId, mat.vendorSellCopper, auctionData);
    const gatherCopperPerHour = Math.round(unitsPerHour * rawSale.netCopper);
    const gatherFormatted = formatRatePerHour(gatherCopperPerHour);

    // Evaluate all direct recipes that consume this material within maxSkill
    const candidateRecipes = (recipesByReagent.get(mat.itemId) ?? []).filter(
      (r) => r.requiredSkill <= maxSkill
    );

    const craftOptions: EvaluatedCraftOption[] = [];

    for (const recipe of candidateRecipes) {
      // Skip multi-day cooldown crafts from continuous hourly G/h calculations
      if (recipe.cooldownHours && recipe.cooldownHours > 0) continue;

      const mainRg = recipe.reagents.find((r) => r.itemId === mat.itemId);
      if (!mainRg || mainRg.count <= 0) continue;

      // Block minor trace filler reagents on large crafts (e.g. 2 Rugged Leather inside a 25 Runecloth bag),
      // while allowing centerpiece 1x-2x reagents on normal recipes (e.g. Ghost Mushroom in LIP, Gold Ore in Golden Rod, Star Ruby in Sniper Scope).
      const nonVendorReagents = recipe.reagents.filter((r) => !r.vendorBuyCopper);
      const nonVendorTotalCount = nonVendorReagents.reduce(
        (acc, r) => acc + r.count,
        0
      );
      if (
        nonVendorReagents.length >= 2 &&
        nonVendorTotalCount >= 12 &&
        mainRg.count <= 3 &&
        mainRg.count / nonVendorTotalCount < 0.22
      ) {
        continue;
      }

      const outSale = getNetItemSale(recipe.itemId, recipe.vendorSellCopper, auctionData);
      let extraReagentsCopper = 0;
      let fullAhReagentsCost = 0;
      let missingReagentPrice = false;
      let canBuyAllReagents = true;

      for (const rg of recipe.reagents) {
        const vendorBuy = rg.vendorBuyCopper;
        const ahBuy = auctionData?.prices[rg.itemId]?.marketCopper;
        const fallbackMatVendor = matById.get(rg.itemId)?.vendorSellCopper ?? 0;

        let unitBuy = 0;
        if (vendorBuy && vendorBuy > 0) {
          unitBuy = ahBuy && ahBuy < vendorBuy ? ahBuy : vendorBuy;
        } else if (ahBuy && ahBuy > 0) {
          unitBuy = ahBuy;
        } else if (rg.itemId === mat.itemId && rawSale.netCopper > 0) {
          unitBuy = rawSale.grossCopper;
          if (!ahBuy || ahBuy <= 0) {
            canBuyAllReagents = false;
          }
        } else if (fallbackMatVendor > 0) {
          missingReagentPrice = true;
          canBuyAllReagents = false;
          unitBuy = fallbackMatVendor * 2;
        } else {
          missingReagentPrice = true;
          canBuyAllReagents = false;
        }

        fullAhReagentsCost += unitBuy * rg.count;
        if (rg.itemId !== mat.itemId) {
          extraReagentsCopper += unitBuy * rg.count;
        }
      }

      const grossCraftRevenueNet = recipe.outputCount * outSale.netCopper;

      // Detect unrealistic AH bait on low/medium demand crafted gear
      let isOutlierBait = false;
      if (
        outSale.channel === "ah" &&
        recipe.demandTier !== "high" &&
        outSale.availableQty <= 2 &&
        fullAhReagentsCost > 0 &&
        outSale.grossCopper > Math.max(fullAhReagentsCost * 4, (recipe.vendorSellCopper || 500) * 8, 35_000)
      ) {
        isOutlierBait = true;
      }

      // Realistic sale value caps extreme bait items to conservative 1.15x reagent cost unless high demand
      const realisticRevenueNet = isOutlierBait
        ? Math.max(recipe.outputCount * recipe.vendorSellCopper, Math.round(fullAhReagentsCost * 1.15))
        : grossCraftRevenueNet;

      const opportunityRawValue = mainRg.count * rawSale.netCopper;
      const netProfitOverRawPerCraft =
        realisticRevenueNet - extraReagentsCopper - opportunityRawValue;
      const ahFlipProfitPerCraft = realisticRevenueNet - fullAhReagentsCost;

      const craftsPerGatherHour = unitsPerHour > 0 ? unitsPerHour / mainRg.count : 0;
      const extraCraftHours = (craftsPerGatherHour * recipe.craftSeconds) / 3600;
      const totalNetFromOneHourGather =
        craftsPerGatherHour * (realisticRevenueNet - extraReagentsCopper);
      const gatherAndCraftCopperPerHour =
        outSale.netCopper > 0 && !missingReagentPrice && craftsPerGatherHour > 0
          ? Math.round(totalNetFromOneHourGather / (1 + extraCraftHours))
          : 0;

      // Realistic Buying on AH + Crafting hourly profit (capped by market turnover / vendor shuffle supply)
      let buyAndCraftCopperPerHour = 0;
      if (
        canBuyAllReagents &&
        !missingReagentPrice &&
        outSale.netCopper > 0 &&
        ahFlipProfitPerCraft > 0
      ) {
        const physicalPerHour = 3600 / (recipe.craftSeconds + 18);
        const absorptionCap =
          outSale.channel === "vendor"
            ? 60
            : recipe.demandTier === "high"
            ? 35
            : recipe.demandTier === "medium"
            ? 12
            : 4;
        const realisticCraftsPerHour = Math.min(physicalPerHour, absorptionCap);
        buyAndCraftCopperPerHour = Math.round(
          ahFlipProfitPerCraft * realisticCraftsPerHour
        );
      }

      const rProf = profById.get(recipe.professionId);
      const reagDesc = recipe.reagents
        .map((r) => `${r.count}x ${isEn ? r.nameEn : r.namePt}`)
        .join(" + ");

      craftOptions.push({
        recipe,
        professionNamePt: rProf ? getProfName(rProf, locale) : recipe.professionId,
        unitGrossPrice: outSale.grossCopper,
        unitNetSaleCopper: outSale.netCopper,
        sellChannel: outSale.channel,
        extraReagentsCopper,
        fullAhReagentsCopper: fullAhReagentsCost,
        canBuyAllReagents,
        missingReagentPrice,
        netProfitOverRawPerCraft,
        gatherAndCraftCopperPerHour,
        gatherAndCraftFormatted: formatRatePerHour(gatherAndCraftCopperPerHour),
        ahFlipProfitPerCraft,
        buyAndCraftCopperPerHour,
        buyAndCraftFormatted: formatRatePerHour(buyAndCraftCopperPerHour),
        isOutlierBait,
        availableOnAh: outSale.availableQty,
        processSummaryPt: `${reagDesc} → ${recipe.outputCount}x ${getRecipeName(
          recipe,
          locale
        )}`,
      });
    }

    craftOptions.sort(
      (a, b) => b.gatherAndCraftCopperPerHour - a.gatherAndCraftCopperPerHour
    );

    const bestCraft =
      craftOptions.find((c) => !c.missingReagentPrice && c.unitNetSaleCopper > 0) ??
      craftOptions[0] ??
      null;

    const bestBuyCraft =
      [...craftOptions]
        .filter((c) => c.canBuyAllReagents && c.buyAndCraftCopperPerHour > 0)
        .sort((a, b) => b.buyAndCraftCopperPerHour - a.buyAndCraftCopperPerHour)[0] ??
      null;

    let recommendation: EvaluatedMaterialRow["recommendation"] = "no_price";
    let recommendationLabelPt = isEn ? "No recent AH price" : "Sem preço recente na AH";
    let advantagePercent = 0;
    let bestOverallCopperPerHour = gatherCopperPerHour;

    if (rawSale.netCopper === 0 && (!bestCraft || bestCraft.gatherAndCraftCopperPerHour <= 0)) {
      recommendation = "no_price";
      recommendationLabelPt = isEn
        ? "Scan AH to calculate"
        : "Escanear AH para calcular";
    } else if (
      bestCraft &&
      !bestCraft.missingReagentPrice &&
      bestCraft.gatherAndCraftCopperPerHour > gatherCopperPerHour * 1.05 &&
      bestCraft.gatherAndCraftCopperPerHour > 0
    ) {
      recommendation = "craft";
      bestOverallCopperPerHour = bestCraft.gatherAndCraftCopperPerHour;
      advantagePercent =
        gatherCopperPerHour > 0
          ? Math.round(
              ((bestCraft.gatherAndCraftCopperPerHour - gatherCopperPerHour) /
                gatherCopperPerHour) *
                100
            )
          : 100;
      const recName = getRecipeName(bestCraft.recipe, locale);
      recommendationLabelPt = isEn
        ? `Craft ${recName} (+${advantagePercent}%)`
        : `Craftar ${recName} (+${advantagePercent}%)`;
    } else if (rawSale.channel === "vendor") {
      recommendation = "vendor_raw";
      recommendationLabelPt = isEn
        ? "Sell directly to Vendor (low AH)"
        : "Vender direto no NPC (AH baixa)";
    } else {
      recommendation = "sell_raw";
      recommendationLabelPt = isEn ? "Sell Raw on AH" : "Vender Bruto no Leilão";
    }

    // Dynamic competition & liquidity diagnosis combining base zone competition + AH availableQty
    let effectiveCompetition = mat.baseCompetition;
    let supplyFeedback = "";
    if (rawSale.channel === "ah") {
      if (rawSale.availableQty >= 400) {
        supplyFeedback = isEn
          ? `High AH supply (${rawSale.availableQty} units) — heavily farmed, competitive pricing.`
          : `Alta oferta na AH (${rawSale.availableQty} unid.) — muita gente coletando, preço competitivo.`;
        if (effectiveCompetition === "low") effectiveCompetition = "medium";
      } else if (rawSale.availableQty > 0 && rawSale.availableQty <= 25) {
        supplyFeedback = isEn
          ? `Scarce on AH (only ${rawSale.availableQty} listed) — sells fast at a fair price!`
          : `Escasso na AH (só ${rawSale.availableQty} unid. listadas) — vende rápido se anunciado no preço justo!`;
      } else if (rawSale.availableQty > 25) {
        supplyFeedback = isEn
          ? `Healthy AH liquidity (${rawSale.availableQty} units available).`
          : `Liquidez saudável na AH (${rawSale.availableQty} unid. disponíveis).`;
      }
    } else if (rawSale.channel === "vendor") {
      supplyFeedback = isEn
        ? `AH price is at or below NPC floor (${encodeMoneyToken(rawSale.netCopper)} guaranteed at vendor).`
        : `Preço da AH está abaixo ou igual ao NPC (${encodeMoneyToken(rawSale.netCopper)} garantidos no mercador).`;
    } else {
      supplyFeedback = isEn
        ? "Item has not appeared in your latest Auctionator scan yet."
        : "Item ainda não apareceu no seu último scan do Auctionator.";
    }

    allEvaluatedRows.push({
      material: mat,
      professionMeta: profMeta,
      activeSource,
      unitsPerHour,
      unitGrossPrice: rawSale.grossCopper,
      unitNetSaleCopper: rawSale.netCopper,
      sellChannel: rawSale.channel,
      availableOnAh: rawSale.availableQty,
      gatherCopperPerHour,
      gatherFormatted,
      bestCraft,
      bestBuyCraft,
      allCrafts: craftOptions,
      recommendation,
      recommendationLabelPt,
      advantagePercent,
      bestOverallCopperPerHour: Math.max(
        bestOverallCopperPerHour,
        bestBuyCraft?.buyAndCraftCopperPerHour ?? 0
      ),
      bestOverallFormatted: formatRatePerHour(
        Math.max(
          bestOverallCopperPerHour,
          bestBuyCraft?.buyAndCraftCopperPerHour ?? 0
        )
      ),
      marketFeedbackPt: supplyFeedback,
      effectiveCompetition,
    });
  }

  // Compute honest verdicts for all 12 professions
  const verdicts: ProfessionVerdict[] = db.professions.map((prof) => {
    if (prof.kind === "gathering" || prof.id === "fishing") {
      const profRows = allEvaluatedRows
        .filter((r) => r.material.professionId === prof.id)
        .sort((a, b) => b.gatherCopperPerHour - a.gatherCopperPerHour);
      const topRow = profRows[0] ?? null;
      const topRate = topRow?.gatherCopperPerHour ?? 0;
      const fmt = formatRatePerHour(topRate);

      // For Mining, check if smelting that same top ore increases hourly return
      const smeltBoost =
        prof.id === "mining" && topRow?.recommendation === "craft"
          ? topRow
          : undefined;

      const tier: ProfessionVerdict["verdictTier"] =
        topRate >= 50_000 ? "excellent" : topRate >= 5_000 ? "situational" : "weak";
      const badge = isEn
        ? tier === "excellent"
          ? "Highly Profitable"
          : tier === "situational"
          ? "Steady Income"
          : "Starter Return"
        : tier === "excellent"
        ? "Altamente Lucrativa"
        : tier === "situational"
        ? "Renda Estável"
        : "Retorno Inicial";

      const targetDesc = topRow?.activeSource
        ? isEn
          ? `${getMaterialName(topRow.material, locale)} in ${getZoneName(
              topRow.activeSource,
              locale
            )} (${getSourceName(topRow.activeSource, locale)})`
          : `${topRow.material.namePt} em ${topRow.activeSource.zoneNamePt} (${topRow.activeSource.namePt})`
        : topRow
        ? getMaterialName(topRow.material, locale)
        : isEn
        ? "No data in bracket"
        : "Sem dados na faixa";

      const extraSmeltTxt = smeltBoost?.bestCraft
        ? isEn
          ? ` Smelting into ${getRecipeName(
              smeltBoost.bestCraft.recipe,
              locale
            )} boosts return to ${encodeMoneyToken(
              smeltBoost.bestCraft.gatherAndCraftCopperPerHour,
              { perHour: true }
            )}!`
          : ` Fundir em ${smeltBoost.bestCraft.recipe.namePt} sobe para ${encodeMoneyToken(
              smeltBoost.bestCraft.gatherAndCraftCopperPerHour,
              { perHour: true }
            )}!`
        : "";

      return {
        profession: prof,
        verdictTier: tier,
        verdictBadgePt: badge,
        headlineCopperPerHour: smeltBoost
          ? Math.max(topRate, smeltBoost.bestOverallCopperPerHour)
          : topRate,
        headlineFormatted: smeltBoost
          ? formatRatePerHour(Math.max(topRate, smeltBoost.bestOverallCopperPerHour))
          : fmt,
        profitableRecipesCount: profRows.filter((r) => r.gatherCopperPerHour > 0).length,
        totalRecipesEvaluated: profRows.length,
        topMaterialRow: topRow,
        topCraftOption: smeltBoost?.bestCraft ?? null,
        analysisTextPt:
          topRate > 0
            ? isEn
              ? `Best direct farm right now: ${targetDesc} yielding ${encodeMoneyToken(
                  topRate,
                  { perHour: true }
                )} with zero multi-step hassle.${extraSmeltTxt}`
              : `Melhor coleta direta agora: ${targetDesc} rendendo ${encodeMoneyToken(
                  topRate,
                  { perHour: true }
                )} sem depender de processos longos.${extraSmeltTxt}`
            : isEn
            ? "No scanned items found for this level bracket."
            : "Nenhum item com preço escaneado para esta faixa de nível.",
      };
    }

    // Crafting / Secondary manufacturing professions
    const relatedCrafts: { row: EvaluatedMaterialRow; craft: EvaluatedCraftOption }[] = [];
    for (const row of allEvaluatedRows) {
      for (const c of row.allCrafts) {
        if (c.recipe.professionId === prof.id && !c.missingReagentPrice && c.unitNetSaleCopper > 0) {
          relatedCrafts.push({ row, craft: c });
        }
      }
    }

    const profitableOverRaw = relatedCrafts.filter((x) => x.craft.netProfitOverRawPerCraft > 0);
    relatedCrafts.sort(
      (a, b) => b.craft.gatherAndCraftCopperPerHour - a.craft.gatherAndCraftCopperPerHour
    );
    profitableOverRaw.sort(
      (a, b) => b.craft.gatherAndCraftCopperPerHour - a.craft.gatherAndCraftCopperPerHour
    );

    const bestPair = profitableOverRaw[0] ?? relatedCrafts[0] ?? null;
    const headlineRate = bestPair?.craft.gatherAndCraftCopperPerHour ?? 0;
    const pName = getProfName(prof, locale);

    let tier: ProfessionVerdict["verdictTier"] = "weak";
    let badge = isEn ? "Better Sell Raw" : "Melhor Vender Bruto";
    let analysisTextPt = isEn
      ? `In your current bracket, most ${pName} recipes return less than selling the raw materials directly on the AH.`
      : `Na sua faixa atual, a maioria das receitas de ${prof.namePt} rende menos do que vender os materiais brutos direto na AH.`;

    if (profitableOverRaw.length >= 3 && headlineRate >= 25_000) {
      tier = "excellent";
      badge = isEn ? "Well Worth It" : "Vale Muito a Pena";
      const recName = getRecipeName(bestPair!.craft.recipe, locale);
      const matName = getMaterialName(bestPair!.row.material, locale);
      analysisTextPt = isEn
        ? `${profitableOverRaw.length} recipes add value over raw mats! Highlight: ${recName} reaches ${encodeMoneyToken(
            bestPair!.craft.gatherAndCraftCopperPerHour,
            { perHour: true }
          )} (net gain of ${encodeMoneyToken(
            bestPair!.craft.netProfitOverRawPerCraft,
            { showPlus: true }
          )} per craft over selling raw ${matName}).`
        : `${profitableOverRaw.length} receitas valorizam o material bruto! Destaque: ${recName} chega a ${encodeMoneyToken(
            bestPair!.craft.gatherAndCraftCopperPerHour,
            { perHour: true }
          )} (lucro líquido de ${encodeMoneyToken(
            bestPair!.craft.netProfitOverRawPerCraft,
            { showPlus: true }
          )} por craft sobre vender ${matName} bruto).`;
    } else if (profitableOverRaw.length >= 1 && bestPair) {
      tier = "situational";
      badge = isEn ? "Worth Specific Picks" : "Compensa em Itens Certos";
      const recName = getRecipeName(bestPair.craft.recipe, locale);
      const matName = getMaterialName(bestPair.row.material, locale);
      analysisTextPt = isEn
        ? `${pName} doesn't profit on random crafts, but crafting ${recName} pays off (${encodeMoneyToken(
            bestPair.craft.gatherAndCraftCopperPerHour,
            { perHour: true }
          )}, earning ${encodeMoneyToken(bestPair.craft.netProfitOverRawPerCraft, {
            showPlus: true,
          })} per craft over selling raw ${matName}).`
        : `${pName} não dá lucro em qualquer receita genérica, mas compensa fabricar ${recName} (${encodeMoneyToken(
            bestPair.craft.gatherAndCraftCopperPerHour,
            { perHour: true }
          )}, ganhando ${encodeMoneyToken(bestPair.craft.netProfitOverRawPerCraft, {
            showPlus: true,
          })} por craft em vez de vender ${matName} cru).`;
    } else if (bestPair) {
      const recName = getRecipeName(bestPair.craft.recipe, locale);
      const matName = getMaterialName(bestPair.row.material, locale);
      analysisTextPt = isEn
        ? `Heads-up in ${pName}: selling raw ${matName} (${encodeMoneyToken(
            bestPair.row.gatherCopperPerHour,
            { perHour: true }
          )}) beats crafting ${recName} (${encodeMoneyToken(
            bestPair.craft.gatherAndCraftCopperPerHour,
            { perHour: true }
          )}). Only craft for skill-ups or when mat prices dip.`
        : `Atenção em ${pName}: hoje vender o material bruto (${matName} a ${encodeMoneyToken(
            bestPair.row.gatherCopperPerHour,
            { perHour: true }
          )}) paga mais do que craftar ${recName} (${encodeMoneyToken(
            bestPair.craft.gatherAndCraftCopperPerHour,
            { perHour: true }
          )}). Só crafte para subir perícia ou se o material cair na AH.`;
    }

    return {
      profession: prof,
      verdictTier: tier,
      verdictBadgePt: badge,
      headlineCopperPerHour: headlineRate,
      headlineFormatted: formatRatePerHour(headlineRate),
      profitableRecipesCount: profitableOverRaw.length,
      totalRecipesEvaluated: relatedCrafts.length,
      topMaterialRow: bestPair?.row ?? null,
      topCraftOption: bestPair?.craft ?? null,
      analysisTextPt,
    };
  });

  verdicts.sort((a, b) => b.headlineCopperPerHour - a.headlineCopperPerHour);

  // Filter rows for table/book display
  let filteredRows = allEvaluatedRows;
  if (filters.professionFilter && filters.professionFilter !== "all") {
    const pf = filters.professionFilter;
    filteredRows = filteredRows.filter(
      (r) =>
        r.material.professionId === pf ||
        r.material.usedByProfessions.includes(pf) ||
        r.allCrafts.some((c) => c.recipe.professionId === pf)
    );
  }
  if (filters.searchQuery && filters.searchQuery.trim().length > 0) {
    const q = filters.searchQuery.trim().toLowerCase();
    filteredRows = filteredRows.filter(
      (r) =>
        r.material.namePt.toLowerCase().includes(q) ||
        r.material.nameEn.toLowerCase().includes(q) ||
        r.activeSource?.namePt.toLowerCase().includes(q) ||
        r.activeSource?.nameEn.toLowerCase().includes(q) ||
        r.activeSource?.zoneNamePt.toLowerCase().includes(q) ||
        r.activeSource?.zoneNameEn.toLowerCase().includes(q) ||
        r.bestCraft?.recipe.namePt.toLowerCase().includes(q) ||
        r.bestCraft?.recipe.nameEn.toLowerCase().includes(q) ||
        r.bestBuyCraft?.recipe.namePt.toLowerCase().includes(q) ||
        r.bestBuyCraft?.recipe.nameEn.toLowerCase().includes(q)
    );
  }
  if (filters.onlyDirectProfitable) {
    filteredRows = filteredRows.filter((r) => r.bestOverallCopperPerHour > 0);
  }

  filteredRows.sort((a, b) => b.bestOverallCopperPerHour - a.bestOverallCopperPerHour);

  const bestGatheringProf =
    verdicts.find(
      (v) => v.profession.kind === "gathering" || v.profession.id === "fishing"
    ) ?? null;
  const bestCraftingProf =
    verdicts.find(
      (v) => v.profession.kind === "crafting" || v.profession.id === "cooking"
    ) ?? null;
  const leatherworkingVerdict =
    verdicts.find((v) => v.profession.id === "leatherworking") ?? null;

  return {
    rows: filteredRows,
    verdicts,
    bestGatheringProf,
    bestCraftingProf,
    leatherworkingVerdict,
  };
}
