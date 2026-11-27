export type ProfessionId =
  | "skinning"
  | "herbalism"
  | "mining"
  | "fishing"
  | "leatherworking"
  | "alchemy"
  | "blacksmithing"
  | "tailoring"
  | "engineering"
  | "enchanting"
  | "cooking"
  | "first-aid";

export type ProfessionKind = "gathering" | "crafting" | "secondary";

export type RarityTier = "common" | "uncommon" | "rare" | "very_rare";
export type RouteQuality = "compact" | "moderate" | "spread" | "dungeon_or_elite";
export type CompetitionLevel = "low" | "medium" | "high" | "extreme";

export interface ProfessionMeta {
  id: ProfessionId;
  skillLine: number;
  namePt: string;
  nameEn: string;
  kind: ProfessionKind;
  pairedWith?: ProfessionId[];
  icon: string;
  shortDescPt: string;
}

export interface GatherSourceTarget {
  type: "monster_skin" | "monster_drop" | "herb_node" | "ore_vein" | "fishing_pool";
  targetId: number;
  namePt: string;
  nameEn: string;
  zoneId: number;
  zoneNamePt: string;
  zoneNameEn: string;
  minLevel: number;
  maxLevel: number;
  requiredSkill: number;
  /** Drop chance or yield per node/kill (e.g., 1.0 = 100% 1 item, 1.8 = avg 1.8 ore per vein, 0.35 = 35% drop) */
  yieldPerAction: number;
  /** Realistic actions (kills/nodes/catches) per hour on this route for an appropriate-level player */
  actionsPerHour: number;
  /** Number of recorded spawn points/clusters in the zone */
  spawnCount: number;
  /** Average nearest-neighbor distance % on zone map (lower = tighter loop) */
  spreadScore: number;
  coordsHint?: string;
  factionHint?: "Horde" | "Alliance" | "Both";
}

export interface MaterialEntry {
  itemId: number;
  namePt: string;
  nameEn: string;
  icon: string;
  quality: number;
  professionId: ProfessionId;
  /** Secondary professions or drop-based crafting professions that farm this directly (e.g., Cloth -> Tailoring, Meat -> Cooking) */
  usedByProfessions: ProfessionId[];
  requiredSkill: number;
  recommendedCharLevel: number;
  vendorSellCopper: number;
  isDirectGather: boolean;
  rarity: RarityTier;
  routeQuality: RouteQuality;
  baseCompetition: CompetitionLevel;
  rarityNotePt: string;
  routeNotePt: string;
  competitionNotePt: string;
  bestSources: GatherSourceTarget[];
}

export interface RecipeReagent {
  itemId: number;
  namePt: string;
  nameEn: string;
  count: number;
  /** Vendor buy price per unit in copper if sold Unlimited by NPC vendors (e.g. Coarse Thread = 10c, Empty Vial = 4c) */
  vendorBuyCopper?: number;
}

export interface CraftRecipeEntry {
  spellId: number;
  itemId: number;
  namePt: string;
  nameEn: string;
  icon: string;
  quality: number;
  professionId: ProfessionId;
  requiredSkill: number;
  outputCount: number;
  craftSeconds: number;
  vendorSellCopper: number;
  reagents: RecipeReagent[];
  cooldownHours?: number;
  demandTier: "high" | "medium" | "low";
  demandNotePt: string;
}

export interface ForeverProfessionsDatabase {
  generatedAt: string;
  gameBuild: string;
  professions: ProfessionMeta[];
  materials: MaterialEntry[];
  recipes: CraftRecipeEntry[];
}

export interface AuctionItemPrice {
  itemId: number;
  /** Latest minimum buyout in copper */
  marketCopper: number;
  /** Lowest seen in recent history */
  recentLowCopper: number;
  /** Highest daily low seen in recent history */
  recentHighCopper: number;
  /** Maximum available quantity seen on AH in latest scan day */
  availableQty: number;
  /** Last scan day number in Auctionator */
  lastSeenDay: number;
  /** NPC vendor sell price if present in Auctionator cache */
  vendorSellCopper?: number;
}

export interface CharacterSnapshot {
  name: string;
  realm: string;
  level: number;
}

export interface ParsedAuctionatorData {
  realmKey: string;
  dbVersion: number;
  totalItemsScanned: number;
  latestScanDay: number;
  fileModifiedIso?: string;
  sourceLabel: string;
  prices: Record<number, AuctionItemPrice>;
  characters: CharacterSnapshot[];
}
