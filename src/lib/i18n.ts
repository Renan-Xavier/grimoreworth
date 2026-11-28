import type {
  CraftRecipeEntry,
  GatherSourceTarget,
  MaterialEntry,
  ProfessionId,
  ProfessionMeta,
} from "../types/market.ts";

export type Locale = "pt" | "en";

export const PROFESSION_SHORT_DESC_EN: Record<ProfessionId, string> = {
  herbalism:
    "Direct map herb gathering for raw Auction House sales or high-liquidity potions and elixirs.",
  mining:
    "Direct extraction of ores, stones, and gems from veins, plus quick smelting into bars.",
  skinning:
    "Instant extraction of leather, hides, and scales when slaying beasts and dragonkin — zero node competition.",
  leatherworking:
    "Turns leather, cured hides, and scales into armor, armor kits, and pre-raid gear (e.g., Devilsaur).",
  alchemy:
    "Converts herbs and fish oils into fast-selling potions, elixirs, flasks, and transmutations.",
  tailoring:
    "Uses cloth and silk dropped directly by humanoids and spiders to craft bags, mooncloth, and robes.",
  blacksmithing:
    "Forges bars and stones into sharpening stones, mithril spurs, keys, shields, and weaponry.",
  engineering:
    "Turns bars, stones, and cloth into explosives, grenades, sapper charges, scopes, and ammo.",
  enchanting:
    "Extracts magic dusts and essences from green gear and crafts wands, oils, and enchanted materials.",
  fishing:
    "Relaxed direct gathering of alchemical fish (Blackmouth, Firefin, Stonescale Eel) and raid food.",
  cooking:
    "Roasts beast meats and caught fish into stat-buffing foods with steady Auction House demand.",
  "first-aid":
    "Converts cloth drops into heavy bandages — useful to check whether crafting beats vendor/AH cloth.",
};

export function getProfName(prof: ProfessionMeta, locale: Locale): string {
  return locale === "en" ? prof.nameEn : prof.namePt;
}

export function getProfDesc(prof: ProfessionMeta, locale: Locale): string {
  return locale === "en"
    ? PROFESSION_SHORT_DESC_EN[prof.id] ?? prof.shortDescPt
    : prof.shortDescPt;
}

export function getMaterialName(mat: MaterialEntry, locale: Locale): string {
  return locale === "en" ? mat.nameEn : mat.namePt;
}

export function getRecipeName(recipe: CraftRecipeEntry, locale: Locale): string {
  return locale === "en" ? recipe.nameEn : recipe.namePt;
}

export function getSourceName(src: GatherSourceTarget, locale: Locale): string {
  if (locale === "pt") return src.namePt;
  if (src.nameEn && !src.nameEn.includes("Desencantar")) return src.nameEn;
  if (src.namePt.includes("Desencantar")) {
    return "Disenchant level-appropriate green items";
  }
  return src.nameEn || src.namePt;
}

export function getZoneName(src: GatherSourceTarget, locale: Locale): string {
  if (locale === "pt") return src.zoneNamePt;
  if (src.zoneNameEn && !src.zoneNameEn.includes("Qualquer Zona")) {
    return src.zoneNameEn;
  }
  if (src.zoneNamePt.includes("Qualquer Zona")) {
    return "Any Zone / Crafted Greens";
  }
  return src.zoneNameEn || src.zoneNamePt;
}

export function getRarityNote(mat: MaterialEntry, locale: Locale): string {
  if (locale === "pt") return mat.rarityNotePt;
  const top = mat.bestSources[0];
  const spawns = top?.spawnCount ?? 0;
  const zone = top ? getZoneName(top, "en") : "key zones";
  if (mat.rarity === "common") {
    return `Abundant spawns (${spawns}+ points in ${zone}) with quick respawn and steady hourly yield.`;
  }
  if (mat.rarity === "uncommon") {
    return `Moderate frequency (${spawns} points in ${zone}); solid loop if you follow the main cluster.`;
  }
  if (mat.rarity === "rare") {
    return `Limited spawns (${spawns} points in ${zone}) or lower drop rate — check AH price before travelling.`;
  }
  return `Scarce high-value spawn (${spawns} recorded points in ${zone}) with long respawn timers.`;
}

export function getRouteNote(mat: MaterialEntry, locale: Locale): string {
  if (locale === "pt") return mat.routeNotePt;
  const top = mat.bestSources[0];
  const zone = top ? getZoneName(top, "en") : "target zone";
  const target = top ? getSourceName(top, "en") : mat.nameEn;
  if (mat.routeQuality === "compact") {
    return `Tight, low-downtime farming loop around ${target} in ${zone} (minimal travel time).`;
  }
  if (mat.routeQuality === "moderate") {
    return `Balanced medium circuit across ${zone} targeting ${target}.`;
  }
  if (mat.routeQuality === "spread") {
    return `Spread-out nodes across ${zone} — mount speed or pairing a second gathering skill helps a lot.`;
  }
  return `Elite or contested area (${target} in ${zone}) — bring combat gear or group up.`;
}

export function getDemandNote(recipe: CraftRecipeEntry, locale: Locale): string {
  if (locale === "pt") return recipe.demandNotePt;
  if (recipe.demandTier === "high") {
    return "High turnover on the Auction House — consumables, bars, and core reagents sell fast.";
  }
  if (recipe.demandTier === "medium") {
    return "Moderate turnover — leveling/pre-raid gear and utility items sell steadily in small batches.";
  }
  return "Slower turnover — craft 1–2 at a time so your deposit fees stay low.";
}

export const UI_COPY = {
  pt: {
    brandTitle: "Grimoreworth: Grimório de Mercado para Profissões",
    brandShort: "Grimoreworth",
    brandTagline: "Grimório de Mercado para Profissões · WoW Forever",
    syncingWow: "Sincronizando com seu WoW Forever...",
    syncBtnLoading: "Lendo Auctionator...",
    syncBtnIdle: "Sincronizar WoW Forever",
    uploadBtnLabel: "Auctionator.lua",
    uploadBtnHoverTitle: "Selecionar ou Atualizar Auctionator.lua",
    uploadBtnHoverBody:
      "Clique para abrir a página de envio do Auctionator.lua, ver o caminho exato na pasta WTF e lembrar de escanear o Leilão no jogo.",
    connectedStatus: (realm: string, count: string, when: string) =>
      `Conectado: ${realm} · ${count} itens lidos (${when})`,
    uploadedStatus: (realm: string, count: string) =>
      `Arquivo carregado: ${realm} · ${count} itens lidos`,
    waitingFileStatus:
      "Envie seu arquivo Auctionator.lua para carregar os preços reais do leilão.",
    langSwitchLabel: "PT-BR",
    langSwitchHint: "Mudar idioma para Inglês (Switch to English)",

    // Gate / Dedicated Auctionator.lua Page
    gateBadge: "Requisito Obrigatório · Addon Auctionator",
    gateTitle: "Grimoreworth: Grimório de Mercado para Profissões",
    gateSubtitle:
      "Descubra na hora qual profissão, monstro, planta ou minério dá mais Ouro/Prata por hora coletando puro ou craftando — direto dos preços reais do seu servidor no WoW Forever.",
    gateAddonNoticeTitle: "⚠️ Atenção: Este site só funciona com o addon Auctionator!",
    gateAddonNoticeBody:
      "O Grimoreworth analisa o banco de preços gravado pelo addon Auctionator (arquivo Auctionator.lua). Sem o addon instalado no seu WoW Forever, o jogo não gera a listagem de preços do mercado.",
    gateChooseBtn: "📂 Escolher Auctionator.lua",
    gateChooseSub:
      "Clique no botão acima ou solte o arquivo Auctionator.lua aqui dentro",
    gateDropActive: "Solte o seu Auctionator.lua aqui para abrir o Grimório!",
    gateScanRemindTitle: "🔔 Não esqueça de ir ao Leilão e escanear o mercado!",
    gateScanRemindSteps: [
      "1. Entre no WoW Forever com o addon Auctionator ativo e vá até o Leilão (Auction House).",
      "2. Clique na aba do Auctionator e rode o Scan Completo (Full Scan) para atualizar os preços.",
      "3. Digite /reload no chat (ou deslogue do personagem) — o WoW só grava o Auctionator.lua no disco ao recarregar a interface ou sair!",
    ],
    gatePathTitle: "📍 Onde pegar o seu arquivo Auctionator.lua na pasta do jogo:",
    gatePathExample:
      "C:\\World of Warcraft\\_forever_\\WTF\\Account\\<SUA_CONTA>\\SavedVariables\\Auctionator.lua",
    gateCopyPathBtn: "Copiar Caminho Base",
    gateCopiedBtn: "Copiado!",
    gatePathExplain:
      "Abra a pasta onde seu WoW Forever está instalado → entre em _forever_ → WTF → Account → abra a pasta com o número/nome da sua conta → SavedVariables → selecione Auctionator.lua.",
    gateAutoDetectedTitle: "✨ WoW Forever detectado neste computador!",
    gateAutoDetectedBtn: (label: string) =>
      `⚡ Carregar direto do meu PC (${label})`,
    gateBackToGrimoireBtn: "← Voltar ao Grimório (manter dados atuais)",

    // Main Spellbook UI
    allProfessionsTitle: "Geral · Todas as Profissões",
    allProfessionsSubtitle:
      "Coleta direta sem enrolação vs. Craft com o mesmo material (em Ouro/h ou Prata/h conforme retorno real)",
    subTabItems: (count: number) => `📜 Melhores Coletas & Crafts (${count})`,
    subTabProfessions: "🏆 Ranking das 12 Profissões",
    bracketLabel: "Faixa:",
    presetAll: "Tudo (Nv 1–60 · Skill 300)",
    presetMyChar: (name: string, lvl: number) =>
      `Meu Personagem (${name} Nv ${lvl}+)`,
    presetBeginner: "Iniciante (Nv 1–20)",
    presetMid: "Intermediário (Nv 21–40)",
    preset3050: "🔥 Worth Nv 30–50",
    minLevelLabel: "Nv mín:",
    maxLevelLabel: "Nv máx:",
    skillLabel: "Skill:",
    searchPlaceholder: "Buscar item, bicho, planta ou mapa...",
    sortAria: "Filtrar e ordenar modo de lucro",
    sortOverall: "Maior Retorno Geral (/h)",
    sortOnlyGather: "Apenas Coletando + Vendendo (/h)",
    sortGatherCraft: "Coletando + Craft (/h)",
    sortBuyCraft: "Comprando + Craft (/h)",
    buyCraftPillPrefix: (name: string) => `Comprar + Craft (${name}):`,
    buyProfitPerCraftLabel: "Lucro/craft:",
    buyCostLine: "Comprar na AH/NPC:",
    buyNetSaleLine: "Venda líq.:",
    gatherOnlyPillPrefix: "Coletar + Vender:",
    ttBuyAndCraft: (prof: string, rec: string) =>
      `Comprando na AH + Craft (${prof} — ${rec}):`,
    ttBuyCostSummary: "Custo total reagentes:",
    ttProfitPerUnit: "Lucro líq./craft:",
    ttNoBuyFlip:
      "Comprando tudo na AH hoje não dá margem positiva — vale mais coletar o material.",
    cardBestGather: "🥇 Melhor Coleta Pura Agora",
    cardBestCraft: "⚒️ Melhor Profissão de Criação",
    cardLwCheck: "🧥 Raio-X: Couraria Ainda Vale a Pena?",
    cardSyncPrompt: "Carregue o Auctionator.lua para calcular.",
    cardLwPrompt: "Avaliando receitas de Couraria vs. venda de couro bruto.",
    cardProfDiag: "Diagnóstico da Profissão (Dados Reais da AH)",
    peakPrefix: "Pico:",
    emptyRowsMsg:
      "Nenhum material encontrado para este filtro de nível/busca. Aumente a faixa de nível ou limpe o campo de busca.",
    unitShort: "Unid.:",
    noAhShort: "Sem AH",
    onAhCount: (qty: number) => `${qty} na AH`,
    gatherPillPrefix: "Coletar:",
    craftPillPrefix: (name: string) => `Craft (${name}):`,
    footerTip:
      "💡 Passe o mouse em qualquer item para ver raridade do spawn, disputa de rota, monstros exatos e cálculo aberto Coletar vs. Craftar.",
    pageCounter: (cur: number, total: number) => `Página ${cur}/${total}`,
    prevPageAria: "Página anterior",
    nextPageAria: "Próxima página",
    generalTab: "Geral",
    professionsNavAria: "Profissões",

    // Badges & Actions
    rarity: {
      common: "Comum",
      uncommon: "Incomum",
      rare: "Raro",
      very_rare: "Muito Raro",
    },
    sourceAction: {
      monster_skin: "Esfolar",
      monster_drop: "Matar",
      herb_node: "Colher",
      ore_vein: "Minerar",
      fishing_pool: "Pescar",
    },
    targetVerb: {
      monster_skin: "Matar e Esfolar",
      monster_drop: "Matar (Drop direto)",
      herb_node: "Colher Planta",
      ore_vein: "Minerar Veio",
      fishing_pool: "Pescar Cardume",
    },

    // ProfessionVerdictPanel
    openChapterTitle: (name: string) => `Abrir capítulo de ${name}`,
    profKindGathering: "Profissão de Coleta Direta",
    profKindCrafting: "Profissão de Criação",
    profKindSecondary: "Profissão Secundária",

    // ItemTooltip
    ttRecLevel: "Nível rec.",
    ttAhPrice: "Preço AH:",
    ttNoScan: "Sem scan",
    ttNpcPaysMore: "(NPC paga mais)",
    ttSectionField: "Avaliação de Campo (Raridade, Rota e Disputa)",
    ttSectionTargets: "Onde Ir Direto (Sem Processos Enrolados)",
    ttSpawnsUnit: (spawns: number, perHour: number) =>
      `${spawns} pontos · ~${perHour} unid./h`,
    ttSectionMath: "Conta na Ponta do Lápis: Coletar Bruto vs. Craftar",
    ttOnlyGather: "Só Coletar e Vender Bruto:",
    ttUnitsNet: (units: number) => `~${units} unid./h × `,
    ttNetSuffix: " líq.",
    ttGatherAndCraft: (prof: string, rec: string) =>
      `Pegar e Craftar (${prof} — ${rec}):`,
    ttProcessPrefix: "Processo:",
    ttExtraReagents: "reagentes extras:",
    ttOutlierWarn:
      "[Aviso: poucas unidades caras na AH — giro lento, ganho ajustado com cautela!]",
    ttNoRecipe:
      "Nenhuma receita direta disponível nesta faixa de perícia — venda o material bruto.",
    rarityLong: {
      common: "Comum (Fácil de achar)",
      uncommon: "Incomum (Frequência moderada)",
      rare: "Raro (Poucos pontos / Respawn lento)",
      very_rare: "Muito Raro (Escasso e disputado)",
    },
    routeLong: {
      compact: "Rota Compacta / Otimizada",
      moderate: "Rota Equilibrada (Circuito médio)",
      spread: "Rota Espalhada (Muita caminhada)",
      dungeon_or_elite: "Alvos Elite / Área Perigosa",
    },
    compLong: {
      low: "Concorrência Baixa (Farm livre)",
      medium: "Concorrência Moderada",
      high: "Muita Gente Coletando (Disputado)",
      extreme: "Disputa Extrema (Patrulhado 24h)",
    },
  },

  en: {
    brandTitle: "Grimoreworth: Profession Market Grimoire",
    brandShort: "Grimoreworth",
    brandTagline: "Profession Market Grimoire · WoW Forever",
    syncingWow: "Syncing with your WoW Forever...",
    syncBtnLoading: "Reading Auctionator...",
    syncBtnIdle: "Sync WoW Forever",
    uploadBtnLabel: "Auctionator.lua",
    uploadBtnHoverTitle: "Choose or Update Auctionator.lua",
    uploadBtnHoverBody:
      "Click to open the Auctionator.lua selection screen, view the exact WTF folder path, and check the Auction House scan reminder.",
    connectedStatus: (realm: string, count: string, when: string) =>
      `Connected: ${realm} · ${count} items read (${when})`,
    uploadedStatus: (realm: string, count: string) =>
      `File loaded: ${realm} · ${count} items read`,
    waitingFileStatus:
      "Select your Auctionator.lua file to load real Auction House prices.",
    langSwitchLabel: "EN",
    langSwitchHint: "Switch language to Portuguese (Mudar para Português)",

    // Gate / Dedicated Auctionator.lua Page
    gateBadge: "Mandatory Requirement · Auctionator Addon",
    gateTitle: "Grimoreworth: Profession Market Grimoire",
    gateSubtitle:
      "Instantly find which profession, monster, herb, or ore yields the most Gold/Silver per hour gathering raw vs. crafting — powered by your real WoW Forever Auction House prices.",
    gateAddonNoticeTitle: "⚠️ Important: This tool only works with the Auctionator addon!",
    gateAddonNoticeBody:
      "Grimoreworth reads the price database saved by the Auctionator addon (Auctionator.lua). Without Auctionator installed in WoW Forever, the game does not record market prices.",
    gateChooseBtn: "📂 Choose Auctionator.lua",
    gateChooseSub:
      "Click the big button above or drag & drop your Auctionator.lua file here",
    gateDropActive: "Drop your Auctionator.lua here to open the Grimoire!",
    gateScanRemindTitle:
      "🔔 Don't forget to visit the Auction House and scan the market!",
    gateScanRemindSteps: [
      "1. Log into WoW Forever with the Auctionator addon enabled and open the Auction House.",
      "2. Open the Auctionator tab and run a Full Scan so market prices are up to date.",
      "3. Type /reload in chat (or log out of your character) — WoW only writes Auctionator.lua to disk when reloading UI or logging out!",
    ],
    gatePathTitle: "📍 Where to find your Auctionator.lua inside your game folder:",
    gatePathExample:
      "C:\\World of Warcraft\\_forever_\\WTF\\Account\\<YOUR_ACCOUNT>\\SavedVariables\\Auctionator.lua",
    gateCopyPathBtn: "Copy Base Path",
    gateCopiedBtn: "Copied!",
    gatePathExplain:
      "Open your WoW Forever installation folder → _forever_ → WTF → Account → open your account ID/name folder → SavedVariables → select Auctionator.lua.",
    gateAutoDetectedTitle: "✨ WoW Forever detected on this computer!",
    gateAutoDetectedBtn: (label: string) =>
      `⚡ Quick-load from my PC (${label})`,
    gateBackToGrimoireBtn: "← Back to Grimoire (keep current data)",

    // Main Spellbook UI
    allProfessionsTitle: "General · All Professions",
    allProfessionsSubtitle:
      "Zero-hassle direct gathering vs. Crafting with the same material (in Gold/h or Silver/h based on real return)",
    subTabItems: (count: number) => `📜 Top Gathers & Crafts (${count})`,
    subTabProfessions: "🏆 All 12 Professions Ranking",
    bracketLabel: "Bracket:",
    presetAll: "All (Lv 1–60 · Skill 300)",
    presetMyChar: (name: string, lvl: number) =>
      `My Character (${name} Lv ${lvl}+)`,
    presetBeginner: "Starter (Lv 1–20)",
    presetMid: "Mid-Level (Lv 21–40)",
    preset3050: "🔥 Worth Lv 30–50",
    minLevelLabel: "Min Lv:",
    maxLevelLabel: "Max Lv:",
    skillLabel: "Skill:",
    searchPlaceholder: "Search item, monster, herb, or zone...",
    sortAria: "Filter and sort profit strategy",
    sortOverall: "Highest Overall Return (/h)",
    sortOnlyGather: "Only Gathering + Selling (/h)",
    sortGatherCraft: "Gathering + Crafting (/h)",
    sortBuyCraft: "Buying + Crafting (/h)",
    buyCraftPillPrefix: (name: string) => `Buy + Craft (${name}):`,
    buyProfitPerCraftLabel: "Profit/craft:",
    buyCostLine: "Buy on AH/NPC:",
    buyNetSaleLine: "Net sale:",
    gatherOnlyPillPrefix: "Gather + Sell:",
    ttBuyAndCraft: (prof: string, rec: string) =>
      `Buying on AH + Craft (${prof} — ${rec}):`,
    ttBuyCostSummary: "Total reagent cost:",
    ttProfitPerUnit: "Net profit/craft:",
    ttNoBuyFlip:
      "Buying all mats on AH right now has no positive margin — gathering is better.",
    cardBestGather: "🥇 Best Pure Gathering Right Now",
    cardBestCraft: "⚒️ Best Crafting Profession",
    cardLwCheck: "🧥 X-Ray: Is Leatherworking Worth It?",
    cardSyncPrompt: "Load Auctionator.lua to calculate.",
    cardLwPrompt: "Evaluating Leatherworking recipes vs. selling raw leather.",
    cardProfDiag: "Profession Diagnosis (Live AH Data)",
    peakPrefix: "Peak:",
    emptyRowsMsg:
      "No materials found for this level/search filter. Increase the level bracket or clear the search box.",
    unitShort: "Unit:",
    noAhShort: "No AH",
    onAhCount: (qty: number) => `${qty} on AH`,
    gatherPillPrefix: "Gather:",
    craftPillPrefix: (name: string) => `Craft (${name}):`,
    footerTip:
      "💡 Hover over any item to inspect spawn rarity, route competition, exact monsters/nodes, and open Gather vs. Craft math.",
    pageCounter: (cur: number, total: number) => `Page ${cur}/${total}`,
    prevPageAria: "Previous page",
    nextPageAria: "Next page",
    generalTab: "General",
    professionsNavAria: "Professions",

    // Badges & Actions
    rarity: {
      common: "Common",
      uncommon: "Uncommon",
      rare: "Rare",
      very_rare: "Very Rare",
    },
    sourceAction: {
      monster_skin: "Skin",
      monster_drop: "Kill",
      herb_node: "Pick",
      ore_vein: "Mine",
      fishing_pool: "Fish",
    },
    targetVerb: {
      monster_skin: "Kill & Skin",
      monster_drop: "Kill (Direct drop)",
      herb_node: "Pick Herb",
      ore_vein: "Mine Vein",
      fishing_pool: "Fish School",
    },

    // ProfessionVerdictPanel
    openChapterTitle: (name: string) => `Open ${name} chapter`,
    profKindGathering: "Direct Gathering Profession",
    profKindCrafting: "Crafting Profession",
    profKindSecondary: "Secondary Profession",

    // ItemTooltip
    ttRecLevel: "Rec. Lv",
    ttAhPrice: "AH Price:",
    ttNoScan: "Not scanned",
    ttNpcPaysMore: "(Vendor pays more)",
    ttSectionField: "Field Assessment (Rarity, Route & Competition)",
    ttSectionTargets: "Where to Go Directly (No Multi-Step Hassle)",
    ttSpawnsUnit: (spawns: number, perHour: number) =>
      `${spawns} spawns · ~${perHour} units/h`,
    ttSectionMath: "Open Math: Gather Raw vs. Craft",
    ttOnlyGather: "Gather & Sell Raw Only:",
    ttUnitsNet: (units: number) => `~${units} units/h × `,
    ttNetSuffix: " net",
    ttGatherAndCraft: (prof: string, rec: string) =>
      `Gather & Craft (${prof} — ${rec}):`,
    ttProcessPrefix: "Process:",
    ttExtraReagents: "extra reagents:",
    ttOutlierWarn:
      "[Warning: very few overpriced units on AH — slow sale, return conservatively capped!]",
    ttNoRecipe:
      "No direct recipe available in this skill bracket — sell the raw material.",
    rarityLong: {
      common: "Common (Easy to find)",
      uncommon: "Uncommon (Moderate spawns)",
      rare: "Rare (Few nodes / Slow respawn)",
      very_rare: "Very Rare (Scarce & contested)",
    },
    routeLong: {
      compact: "Compact / Optimized Loop",
      moderate: "Balanced Route (Medium loop)",
      spread: "Spread-Out Route (Lots of walking)",
      dungeon_or_elite: "Elite Targets / Dangerous Area",
    },
    compLong: {
      low: "Low Competition (Free farm)",
      medium: "Moderate Competition",
      high: "Heavily Farmed (Contested)",
      extreme: "Extreme Competition (Camped 24/7)",
    },
  },
} as const;
