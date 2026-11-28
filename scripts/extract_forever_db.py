"""
Extracts real WoW Forever profession materials, gathering nodes, monster drops/skinning,
route density/rarity diagnostics, crafting recipes, and pt-BR translations from the
local WoW Forever installation (100% read-only) into src/data/forever-professions-db.json.
"""
from __future__ import annotations

import json
import math
import re
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

WOW_ROOT = Path(r"C:\World of Warcraft\_forever_")
ADDONS = WOW_ROOT / "Interface" / "AddOns"


def _discover_savedvars(wow_root: Path) -> Path:
    acct_root = wow_root / "WTF" / "Account"
    if acct_root.exists():
        candidates = [
            p / "SavedVariables"
            for p in acct_root.iterdir()
            if p.is_dir() and p.name != "SavedVariables" and (p / "SavedVariables" / "Auctionator.lua").exists()
        ]
        if candidates:
            return max(candidates, key=lambda d: (d / "Auctionator.lua").stat().st_mtime)
    return acct_root / "SavedVariables"


SAVEDVARS = _discover_savedvars(WOW_ROOT)
OUT_PATH = Path(__file__).resolve().parent.parent / "src" / "data" / "forever-professions-db.json"

BASE60 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWYabcdefghijklmnopqrstuvwy+/"
B60_IDX = {ch: idx for idx, ch in enumerate(BASE60)}


def unesc(val: str) -> str:
    if "%" in val:
        try:
            return urllib.parse.unquote(val)
        except Exception:
            return val
    return val


def load_ptbr_names() -> dict[str, dict[int, str]]:
    out: dict[str, dict[int, str]] = {"item": {}, "npc": {}, "object": {}, "map": {}}
    names_file = ADDONS / "Polestar_ptBR" / "Names.lua"
    if not names_file.exists():
        return out
    text = names_file.read_text(encoding="utf-8", errors="replace")
    pattern = re.compile(r'R\("(\w+)",\s*\d+,\s*\d+,\s*\[\[(.*?)\]\]\)', re.DOTALL)
    for m in pattern.finditer(text):
        kind, body = m.group(1), m.group(2)
        if kind not in out:
            continue
        bucket = out[kind]
        for line in body.splitlines():
            if "\t" not in line:
                continue
            sid, name = line.split("\t", 1)
            sid = sid.strip()
            if sid.isdigit():
                bucket[int(sid)] = unesc(name.strip())
    return out


def parse_codex_chunk_file(path: Path) -> tuple[dict[int, tuple[str, str]], dict[int, str]]:
    """Returns (names_map[id -> (flags, english_name)], recs_map[id -> rec_str])."""
    names_map: dict[int, tuple[str, str]] = {}
    recs_map: dict[int, str] = {}
    if not path.exists():
        return names_map, recs_map
    text = path.read_text(encoding="utf-8", errors="replace")
    # Match C.Register("group", "names_str", "recs_str"...) or without recs_str
    m = re.search(r'C\.Register\("[^"]+",\s*"((?:[^"\\]|\\.)*)"(?:,\s*"((?:[^"\\]|\\.)*)"|\s*,\s*nil)', text, re.DOTALL)
    if not m:
        return names_map, recs_map

    def decode_lua_str(s: str) -> str:
        return s.replace(r"\n", "\n").replace(r"\t", "\t").replace(r'\"', '"').replace(r"\\", "\\")

    names_blob = decode_lua_str(m.group(1))
    recs_blob = decode_lua_str(m.group(2)) if m.group(2) else ""

    for line in names_blob.splitlines():
        if not line or "\t" not in line:
            continue
        parts = line.split("\t", 2)
        if len(parts) == 3 and parts[0].isdigit():
            names_map[int(parts[0])] = (parts[1], parts[2])

    for line in recs_blob.splitlines():
        if not line or "\t" not in line:
            continue
        sid, rec = line.split("\t", 1)
        if sid.isdigit():
            recs_map[int(sid)] = rec
    return names_map, recs_map


def load_codex_data() -> tuple[
    dict[int, dict[str, Any]],
    dict[int, dict[str, Any]],
    dict[int, str],
]:
    codex_dir = ADDONS / "Polestar_Codex"
    zones_en: dict[int, str] = {}
    z_names, _ = parse_codex_chunk_file(codex_dir / "Zones1.lua")
    for zid, (_, zname) in z_names.items():
        zones_en[zid] = zname

    npcs: dict[int, dict[str, Any]] = {}
    for fname in ["Npcs1.lua", "Npcs2.lua", "Npcs3.lua", "Rares1.lua"]:
        n_names, n_recs = parse_codex_chunk_file(codex_dir / fname)
        for nid, (_, nname) in n_names.items():
            rec = n_recs.get(nid, "")
            t = rec.split(";")
            lvl = int(t[0]) if len(t) > 0 and t[0].isdigit() else 1
            lvl_max = int(t[1]) if len(t) > 1 and t[1].isdigit() else lvl
            faction = t[2] if len(t) > 2 and t[2] else "Both"
            flags = t[3] if len(t) > 3 else ""
            inst = unesc(t[4]) if len(t) > 4 and t[4] else ""
            # Spawn groups start at index 7 until optional z/t/v tail
            end_idx = len(t)
            while end_idx > 7 and t[end_idx - 1][:1] in ("z", "t", "v"):
                end_idx -= 1
            zone_spawns: dict[int, list[tuple[float, float]]] = {}
            for g_str in t[7:end_idx]:
                if not g_str:
                    continue
                g = g_str.split(",")
                if len(g) >= 4 and g[0].isdigit():
                    z_id = int(g[0])
                    pts = zone_spawns.setdefault(z_id, [])
                    for k in range(2, len(g) - 1, 2):
                        try:
                            pts.append((float(g[k]) / 10.0, float(g[k + 1]) / 10.0))
                        except ValueError:
                            pass
            npcs[nid] = {
                "id": nid,
                "nameEn": nname,
                "level": lvl,
                "levelMax": lvl_max,
                "faction": faction,
                "elite": ("e" in flags) or ("b" in flags),
                "rare": "r" in flags,
                "instance": inst,
                "zoneSpawns": zone_spawns,
            }

    items: dict[int, dict[str, Any]] = {}
    for i in range(1, 7):
        i_names, i_recs = parse_codex_chunk_file(codex_dir / f"Items{i}.lua")
        for iid, (qflag, iname) in i_names.items():
            q_match = re.match(r"^(\d*)", qflag)
            qual = int(q_match.group(1)) if q_match and q_match.group(1) else 1
            rec = i_recs.get(iid, "")
            t = rec.split(";") if rec else []
            req_lvl = int(t[1]) if len(t) > 1 and t[1].isdigit() else 1
            drops: list[tuple[int, float]] = []
            vendor_buy: int | None = None
            for src_str in t[7:]:
                if not src_str:
                    continue
                lead = src_str[0]
                parts = src_str[1:].split(",")
                if lead == "d" and len(parts) >= 1 and parts[0].isdigit():
                    npc_id = int(parts[0])
                    chance = float(parts[1]) if len(parts) >= 2 and parts[1] else 15.0
                    drops.append((npc_id, chance))
                elif lead == "v" and len(parts) >= 2 and parts[1].isdigit():
                    limited = len(parts) >= 3 and parts[2] == "1"
                    if not limited:
                        cost = int(parts[1])
                        if cost > 0 and (vendor_buy is None or cost < vendor_buy):
                            vendor_buy = cost
            items[iid] = {
                "id": iid,
                "nameEn": iname,
                "quality": qual,
                "reqLevel": req_lvl,
                "drops": drops,
                "vendorBuy": vendor_buy,
            }

    return items, npcs, zones_en


def compute_spread_score(points: list[tuple[float, float]]) -> float:
    if len(points) <= 1:
        return 25.0
    # Sample up to 80 points for fast nearest-neighbor distance
    pts = points[:80]
    dists: list[float] = []
    for idx, (x1, y1) in enumerate(pts):
        best = 999.0
        for jdx, (x2, y2) in enumerate(pts):
            if idx == jdx:
                continue
            d = math.hypot(x1 - x2, y1 - y2)
            if d < best:
                best = d
        if best < 999.0:
            dists.append(best)
    return round(sum(dists) / len(dists), 2) if dists else 20.0


def load_gather_data() -> dict[str, dict[str, Any]]:
    """Parses Polestar/Core/GatherData.lua for exact herb, mining, and fishing node clusters per map."""
    gpath = ADDONS / "Polestar" / "Core" / "GatherData.lua"
    result: dict[str, dict[str, Any]] = {}
    if not gpath.exists():
        return result
    text = gpath.read_text(encoding="utf-8", errors="replace")
    kinds: list[tuple[str, int, int]] = []
    for m in re.finditer(r'\{\s*"([^"]+)",\s*(\d+),\s*(\d+),', text):
        kinds.append((m.group(1), int(m.group(2)), int(m.group(3))))

    for name_en, skill_line, req_skill in kinds:
        result[name_en] = {
            "nameEn": name_en,
            "skillLine": skill_line,
            "reqSkill": req_skill,
            "zones": {},
            "totalSpawns": 0,
        }

    for m in re.finditer(r'\[(\d+)\]\s*=\s*"([^"]+)"', text):
        map_id = int(m.group(1))
        if map_id in (947, 1414, 1415, 1463, 1464):  # Skip continent overview maps
            continue
        chunks = m.group(2).split(";")
        for seg in chunks[1:]:
            if ":" not in seg:
                continue
            k_str, coords_str = seg.split(":", 1)
            if not k_str.isdigit():
                continue
            k_idx = int(k_str) - 1
            if not (0 <= k_idx < len(kinds)):
                continue
            name_en = kinds[k_idx][0]
            pts: list[tuple[float, float]] = []
            for p in range(0, len(coords_str) - 3, 4):
                c0, c1, c2, c3 = coords_str[p], coords_str[p + 1], coords_str[p + 2], coords_str[p + 3]
                if c0 in B60_IDX and c1 in B60_IDX and c2 in B60_IDX and c3 in B60_IDX:
                    x = ((B60_IDX[c0] * 60 + B60_IDX[c1]) / 3599.0) * 100.0
                    y = ((B60_IDX[c2] * 60 + B60_IDX[c3]) / 3599.0) * 100.0
                    pts.append((round(x, 1), round(y, 1)))
            if pts:
                entry = result[name_en]
                entry["zones"][map_id] = pts
                entry["totalSpawns"] += len(pts)

    return result


def load_vendor_sell_cache() -> dict[int, int]:
    vcache: dict[int, int] = {}
    apath = SAVEDVARS / "Auctionator.lua"
    if not apath.exists():
        return vcache
    raw = apath.read_bytes().decode("latin-1")
    m = re.search(r"AUCTIONATOR_VENDOR_PRICE_CACHE\s*=\s*\{(.*?)\n\}", raw, re.DOTALL)
    if not m:
        return vcache
    for line in m.group(1).splitlines():
        lm = re.search(r'\["(\d+)"\]\s*=\s*([\d.]+)', line)
        if lm:
            vcache[int(lm.group(1))] = int(round(float(lm.group(2))))
    return vcache


def load_guide_crafts() -> list[dict[str, Any]]:
    gpath = ADDONS / "Polestar_Guides" / "Guides.lua"
    crafts: list[dict[str, Any]] = []
    if not gpath.exists():
        return crafts
    text = gpath.read_text(encoding="utf-8", errors="replace")
    # Extract craft goals from profession sections (lines after forever/professions/alchemy.guide)
    idx = text.find("-- Source: forever/professions/alchemy.guide")
    if idx < 0:
        return crafts
    prof_text = text[idx:]
    # Unescape \" inside stepsSrc strings for clean regex matching
    clean = prof_text.replace(r'\"', '"')
    pattern = re.compile(
        r'\{\s*t\s*=\s*"craft",\s*spell\s*=\s*(\d+),\s*spellName\s*=\s*"([^"]+)"'
        r'(?:,\s*item\s*=\s*(\d+),\s*itemName\s*=\s*"([^"]+)")?'
        r',\s*skillLine\s*=\s*(\d+)'
        r'(?:,\s*untilSkill\s*=\s*(\d+))?'
        r'(?:,\s*yellow\s*=\s*(\d+))?'
        r'(?:,\s*grey\s*=\s*(\d+))?'
        r'.*?reagents\s*=\s*\{(.*?)\}\s*\}',
        re.DOTALL,
    )
    reagent_pat = re.compile(r'\{\s*item\s*=\s*(\d+),\s*itemName\s*=\s*"([^"]+)",\s*count\s*=\s*(\d+)\s*\}')
    seen_spells: set[int] = set()
    for m in pattern.finditer(clean):
        spell_id = int(m.group(1))
        if spell_id in seen_spells or not m.group(3):
            continue
        seen_spells.add(spell_id)
        item_id = int(m.group(3))
        skill_line = int(m.group(5))
        yellow = int(m.group(7)) if m.group(7) else (int(m.group(6)) - 20 if m.group(6) else 1)
        req_skill = max(1, yellow - 25)
        reagents = []
        for rm in reagent_pat.finditer(m.group(9)):
            reagents.append({
                "itemId": int(rm.group(1)),
                "nameEn": rm.group(2),
                "count": int(rm.group(3)),
            })
        if reagents:
            crafts.append({
                "spellId": spell_id,
                "itemId": item_id,
                "nameEn": m.group(4) or m.group(2),
                "skillLine": skill_line,
                "requiredSkill": req_skill,
                "reagents": reagents,
            })
    return crafts


PROFESSIONS_META = [
    {
        "id": "herbalism",
        "skillLine": 182,
        "namePt": "Herborismo",
        "nameEn": "Herbalism",
        "kind": "gathering",
        "pairedWith": ["alchemy"],
        "icon": "trade_herbalism",
        "shortDescPt": "Coleta direta de ervas pelo mapa para venda bruta na AH ou produção de poções e elixires.",
    },
    {
        "id": "mining",
        "skillLine": 186,
        "namePt": "Mineração",
        "nameEn": "Mining",
        "kind": "gathering",
        "pairedWith": ["blacksmithing", "engineering"],
        "icon": "trade_mining",
        "shortDescPt": "Extração direta de minérios, pedras e gemas em veios, incluindo fundição rápida em barras.",
    },
    {
        "id": "skinning",
        "skillLine": 393,
        "namePt": "Esfolamento",
        "nameEn": "Skinning",
        "kind": "gathering",
        "pairedWith": ["leatherworking"],
        "icon": "inv_misc_pelt_wolf_01",
        "shortDescPt": "Extração instantânea de couros, peles e escamas ao abater feras e draconianos — zero disputa de nó.",
    },
    {
        "id": "leatherworking",
        "skillLine": 165,
        "namePt": "Couraria",
        "nameEn": "Leatherworking",
        "kind": "crafting",
        "pairedWith": ["skinning"],
        "icon": "trade_leatherworking",
        "shortDescPt": "Transforma couros, peles curadas e escamas em armaduras, kits de reforço e peças pré-raid (ex.: Demossauro).",
    },
    {
        "id": "alchemy",
        "skillLine": 171,
        "namePt": "Alquimia",
        "nameEn": "Alchemy",
        "kind": "crafting",
        "pairedWith": ["herbalism", "fishing"],
        "icon": "trade_alchemy",
        "shortDescPt": "Converte ervas e óleos de peixe em poções, elixires, frascos e transmutações de altíssima liquidez.",
    },
    {
        "id": "tailoring",
        "skillLine": 197,
        "namePt": "Alfaiataria",
        "nameEn": "Tailoring",
        "kind": "crafting",
        "pairedWith": ["enchanting"],
        "icon": "trade_tailoring",
        "shortDescPt": "Usa panos e sedas dropados diretamente de humanoides e aranhas para criar bolsas, tecidos lunares e vestes.",
    },
    {
        "id": "blacksmithing",
        "skillLine": 164,
        "namePt": "Ferraria",
        "nameEn": "Blacksmithing",
        "kind": "crafting",
        "pairedWith": ["mining"],
        "icon": "trade_blacksmithing",
        "shortDescPt": "Forja barras e pedras em pedras de afiar, esporas de mithril, chaves, escudos e armas/placas.",
    },
    {
        "id": "engineering",
        "skillLine": 202,
        "namePt": "Engenharia",
        "nameEn": "Engineering",
        "kind": "crafting",
        "pairedWith": ["mining"],
        "icon": "trade_engineering",
        "shortDescPt": "Transforma barras, pedras e panos em explosivos, granadas, cargas de sapador, miras e munições.",
    },
    {
        "id": "enchanting",
        "skillLine": 333,
        "namePt": "Encantamento",
        "nameEn": "Enchanting",
        "kind": "crafting",
        "pairedWith": ["tailoring"],
        "icon": "trade_engraving",
        "shortDescPt": "Extrai pós e essências mágicas de itens verdes e confecciona varinhas, óleos e materiais encantados.",
    },
    {
        "id": "fishing",
        "skillLine": 356,
        "namePt": "Pesca",
        "nameEn": "Fishing",
        "kind": "secondary",
        "pairedWith": ["cooking", "alchemy"],
        "icon": "trade_fishing",
        "shortDescPt": "Coleta direta e tranquila de peixes alquímicos (Boca-negra, Enguia, Pinafogo) e culinários de alto giro.",
    },
    {
        "id": "cooking",
        "skillLine": 185,
        "namePt": "Culinária",
        "nameEn": "Cooking",
        "kind": "secondary",
        "pairedWith": ["fishing", "skinning"],
        "icon": "inv_misc_food_15",
        "shortDescPt": "Assa carnes de feras e peixes pescados em comidas com bônus de atributos muito procuradas.",
    },
    {
        "id": "first-aid",
        "skillLine": 129,
        "namePt": "Primeiros Socorros",
        "nameEn": "First Aid",
        "kind": "secondary",
        "pairedWith": [],
        "icon": "spell_holy_sealofsacrifice",
        "shortDescPt": "Converte panos brutos diretamente em bandagens e antídotos (útil para comparar venda na AH/NPC vs. pano puro).",
    },
]

SKILLLINE_TO_PROF = {p["skillLine"]: p["id"] for p in PROFESSIONS_META}

UIMAP_PTBR: dict[int, str] = {
    1411: "Durotar",
    1412: "Mulgore",
    1413: "Sertões (The Barrens)",
    1416: "Montanhas de Alterac",
    1417: "Planalto Arathi",
    1418: "Ermos (Badlands)",
    1419: " Barreira do Inferno (Blasted Lands)",
    1420: "Clareiras de Tirisfal",
    1421: "Floresta de Pinhaprata",
    1422: "Terras Pestilentas Ocidentais",
    1423: "Terras Pestilentas Orientais",
    1424: "Contraforte de Eira dos Montes",
    1425: "Terras Agrestes (Hinterlands)",
    1426: "Dun Morogh",
    1427: "Garganta Abrasadora",
    1428: "Estepes Ardentes",
    1429: "Floresta de Elwynn",
    1430: "Trilha do Vento Morto",
    1431: "Floresta do Crepúsculo",
    1432: "Loch Modan",
    1433: "Montanhas Cristarrubra",
    1434: "Selva do Espinhaço (STV)",
    1435: "Pântano das Mágoas",
    1436: "Cerro Oeste (Westfall)",
    1437: "Pantanal (Wetlands)",
    1438: "Teldrassil",
    1439: "Costa Negra",
    1440: "Vale Gris (Ashenvale)",
    1441: "Mil Agulhas",
    1442: "Cordilheira das Torres de Pedra",
    1443: "Desolação",
    1444: "Feralas",
    1445: "Pântano Vadeoso",
    1446: "Tanaris",
    1447: "Azshara",
    1448: "Selva Maleva (Felwood)",
    1449: "Cratera Un'Goro",
    1450: "Clareira da Lua",
    1451: "Silithus",
    1452: "Hibérnia (Winterspring)",
    1453: "Ventobravo",
    1454: "Orgrimmar",
    1455: "Altaforja",
    1456: "Penhasco do Trovão",
    1457: "Darnassus",
    1458: "Cidade Baixa",
    2482: "Monte Hyjal",
    2521: "Ilha de Zephras",
    2524: "Ilhas Lançanegra",
    2548: "Campinas do Rio (Riverglades)",
    2652: "Shen'dralas",
}

ZONE_LEVELS: dict[int, tuple[int, int, str]] = {
    1411: (1, 10, "low"),     # Durotar
    1412: (1, 10, "low"),     # Mulgore
    1413: (10, 25, "medium"), # The Barrens
    1416: (30, 40, "medium"), # Alterac Mountains
    1417: (30, 40, "medium"), # Arathi Highlands
    1418: (35, 45, "high"),   # Badlands
    1419: (45, 55, "high"),   # Blasted Lands
    1420: (1, 10, "low"),     # Tirisfal Glades
    1421: (10, 20, "low"),    # Silverpine Forest
    1422: (50, 58, "high"),   # Western Plaguelands
    1423: (53, 60, "extreme"),# Eastern Plaguelands
    1424: (20, 32, "medium"), # Hillsbrad Foothills
    1425: (40, 50, "medium"), # The Hinterlands
    1426: (1, 10, "low"),     # Dun Morogh
    1427: (43, 50, "high"),   # Searing Gorge
    1428: (50, 58, "extreme"),# Burning Steppes
    1429: (1, 10, "low"),     # Elwynn Forest
    1430: (50, 60, "medium"), # Deadwind Pass
    1431: (18, 30, "medium"), # Duskwood
    1432: (10, 20, "low"),    # Loch Modan
    1433: (15, 25, "medium"), # Redridge Mountains
    1434: (30, 45, "high"),   # Stranglethorn Vale
    1435: (35, 45, "medium"), # Swamp of Sorrows
    1436: (10, 20, "low"),    # Westfall
    1437: (20, 30, "medium"), # Wetlands
    1438: (1, 10, "low"),     # Teldrassil
    1439: (10, 20, "low"),    # Darkshore
    1440: (18, 30, "medium"), # Ashenvale
    1441: (25, 35, "medium"), # Thousand Needles
    1442: (15, 27, "low"),    # Stonetalon Mountains
    1443: (30, 40, "low"),    # Desolace
    1444: (40, 50, "medium"), # Feralas
    1445: (35, 45, "low"),    # Dustwallow Marsh
    1446: (40, 50, "high"),   # Tanaris
    1447: (45, 55, "high"),   # Azshara
    1448: (48, 55, "high"),   # Felwood
    1449: (48, 55, "extreme"),# Un'Goro Crater
    1451: (55, 60, "high"),   # Silithus
    1452: (53, 60, "extreme"),# Winterspring
    2482: (55, 60, "high"),   # Mount Hyjal
    2521: (1, 15, "low"),     # Zephras Isle
    2524: (1, 12, "low"),     # Darkspear Islands
    2548: (20, 35, "low"),    # Riverglades
}

UNLIMITED_VENDOR_REAGENTS: dict[int, int] = {
    3371: 4,     # Empty Vial
    3372: 40,    # Leaded Vial
    8925: 500,   # Crystal Vial
    18256: 4000, # Imbued Vial
    2320: 10,    # Coarse Thread
    2321: 100,   # Fine Thread
    4291: 500,   # Silken Thread
    8343: 2000,  # Heavy Silken Thread
    14341: 5000, # Rune Thread
    2324: 25,    # Bleach
    2325: 100,   # Black Dye
    2604: 50,    # Red Dye
    2605: 100,   # Green Dye
    4340: 350,   # Gray Dye
    4341: 500,   # Yellow Dye
    4342: 2500,  # Purple Dye
    6260: 50,    # Blue Dye
    6261: 1000,  # Orange Dye
    10290: 2500, # Pink Dye
    4289: 50,    # Salt
    2678: 10,    # Mild Spices
    2692: 40,    # Hot Spices
    3713: 160,   # Soothing Spices
    159: 5,      # Refreshing Spring Water
    1179: 125,   # Ice Cold Milk
    2880: 100,   # Weak Flux
    3466: 2000,  # Strong Flux
    3857: 500,   # Coal
    4470: 38,    # Simple Wood
    11291: 4500, # Star Wood
    4399: 200,   # Wooden Stock
    4400: 2000,  # Heavy Stock
    10647: 2000, # Engineer's Ink
    10648: 500,  # Blank Parchment
}

# Curated direct-gathering materials covering all 12 professions (node gathering + direct mob skinning/drops)
# Format: (itemId, nameEn, icon, profId, usedBy, reqSkill, recLvl, nodeKindOrNone, yieldMult, vendorSell, skinOrDropTargets)
CURATED_MATERIALS: list[dict[str, Any]] = [
    # --- HERBALISM (182) ---
    {"itemId": 2447, "nameEn": "Peacebloom", "icon": "inv_misc_flower_02", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 1, "lvl": 5, "node": "Peacebloom", "yield": 1.6, "vendor": 10},
    {"itemId": 765, "nameEn": "Silverleaf", "icon": "inv_misc_herb_10", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 1, "lvl": 5, "node": "Silverleaf", "yield": 1.6, "vendor": 10},
    {"itemId": 2449, "nameEn": "Earthroot", "icon": "inv_misc_herb_07", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 15, "lvl": 8, "node": "Earthroot", "yield": 1.6, "vendor": 20},
    {"itemId": 785, "nameEn": "Mageroyal", "icon": "inv_jewelry_talisman_03", "prof": "herbalism", "usedBy": ["alchemy", "cooking"], "skill": 50, "lvl": 12, "node": "Mageroyal", "yield": 1.6, "vendor": 20},
    {"itemId": 2450, "nameEn": "Briarthorn", "icon": "inv_misc_root_01", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 70, "lvl": 15, "node": "Briarthorn", "yield": 1.6, "vendor": 25},
    {"itemId": 2452, "nameEn": "Swiftthistle", "icon": "inv_misc_herb_04", "prof": "herbalism", "usedBy": ["alchemy", "cooking"], "skill": 50, "lvl": 15, "node": "Briarthorn", "yield": 0.42, "vendor": 15, "extraRarity": "uncommon", "extraNote": "Erva bônus (proc ~35-40% ao colher Cardo-veloz / Mageroyal e Briarthorn); muito procurada por Ladinos (Chá de Cardo) e Poção de Rapidez!"},
    {"itemId": 3820, "nameEn": "Stranglekelp", "icon": "inv_misc_herb_11", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 85, "lvl": 18, "node": "Stranglekelp", "yield": 1.7, "vendor": 100},
    {"itemId": 2453, "nameEn": "Bruiseweed", "icon": "inv_misc_herb_01", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 100, "lvl": 20, "node": "Bruiseweed", "yield": 1.7, "vendor": 25},
    {"itemId": 3355, "nameEn": "Wild Steelbloom", "icon": "inv_misc_flower_01", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 115, "lvl": 24, "node": "Wild Steelbloom", "yield": 1.6, "vendor": 50},
    {"itemId": 3369, "nameEn": "Grave Moss", "icon": "inv_misc_dust_02", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 120, "lvl": 25, "node": "Grave Moss", "yield": 1.5, "vendor": 50, "extraRarity": "rare", "extraNote": "Nasce apenas em cemitérios e criptas (poucos pontos por mapa, disputa alta por causa da Poção de Proteção contra Sombra)."},
    {"itemId": 3356, "nameEn": "Kingsblood", "icon": "inv_misc_herb_03", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 125, "lvl": 26, "node": "Kingsblood", "yield": 1.8, "vendor": 30},
    {"itemId": 3357, "nameEn": "Liferoot", "icon": "inv_misc_root_02", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 150, "lvl": 30, "node": "Liferoot", "yield": 1.7, "vendor": 75},
    {"itemId": 3818, "nameEn": "Fadeleaf", "icon": "inv_misc_herb_12", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 160, "lvl": 32, "node": "Fadeleaf", "yield": 1.6, "vendor": 125},
    {"itemId": 3821, "nameEn": "Goldthorn", "icon": "inv_misc_herb_15", "prof": "herbalism", "usedBy": ["alchemy", "cooking"], "skill": 170, "lvl": 34, "node": "Goldthorn", "yield": 1.7, "vendor": 150},
    {"itemId": 3358, "nameEn": "Khadgar's Whisker", "icon": "inv_misc_herb_08", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 185, "lvl": 36, "node": "Khadgar's Whisker", "yield": 1.7, "vendor": 175},
    {"itemId": 3819, "nameEn": "Wintersbite", "icon": "inv_misc_flower_03", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 195, "lvl": 38, "node": "Wintersbite", "yield": 1.6, "vendor": 200},
    {"itemId": 8153, "nameEn": "Wildvine", "icon": "inv_misc_herb_03", "prof": "herbalism", "usedBy": ["tailoring", "leatherworking", "alchemy"], "skill": 210, "lvl": 38, "yield": 0.16, "vendor": 250, "extraRarity": "uncommon", "extraNote": "Drop direto de Trolls nv 35-48 (Selva do Espinhaço / Terras Agrestes) e proc ao colher Lótus Roxo — super valorizado para set Tecido Onírico (Dreamweave)!"},
    {"itemId": 4625, "nameEn": "Firebloom", "icon": "inv_misc_herb_19", "prof": "herbalism", "usedBy": ["alchemy", "tailoring"], "skill": 205, "lvl": 42, "node": "Firebloom", "yield": 1.7, "vendor": 150},
    {"itemId": 8831, "nameEn": "Purple Lotus", "icon": "inv_misc_herb_17", "prof": "herbalism", "usedBy": ["alchemy", "tailoring"], "skill": 210, "lvl": 43, "node": "Purple Lotus", "yield": 1.7, "vendor": 300},
    {"itemId": 8836, "nameEn": "Arthas' Tears", "icon": "inv_misc_herb_13", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 220, "lvl": 45, "node": "Arthas' Tears", "yield": 1.7, "vendor": 95},
    {"itemId": 8838, "nameEn": "Sungrass", "icon": "inv_misc_herb_18", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 230, "lvl": 46, "node": "Sungrass", "yield": 1.8, "vendor": 130},
    {"itemId": 8839, "nameEn": "Blindweed", "icon": "inv_misc_herb_14", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 235, "lvl": 47, "node": "Blindweed", "yield": 1.7, "vendor": 225},
    {"itemId": 8845, "nameEn": "Ghost Mushroom", "icon": "inv_mushroom_08", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 245, "lvl": 48, "node": "Ghost Mushroom", "yield": 1.3, "vendor": 375, "extraRarity": "rare", "extraNote": "Nasce exclusivamente dentro de cavernas (Terras Agrestes / Maraudon), respawn lento mas ótimo preço unitário."},
    {"itemId": 8846, "nameEn": "Gromsblood", "icon": "inv_misc_herb_16", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 250, "lvl": 50, "node": "Gromsblood", "yield": 1.7, "vendor": 250},
    {"itemId": 13464, "nameEn": "Golden Sansam", "icon": "inv_misc_herb_sansamroot", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 260, "lvl": 52, "node": "Golden Sansam", "yield": 1.8, "vendor": 200},
    {"itemId": 13463, "nameEn": "Dreamfoil", "icon": "inv_misc_herb_dreamfoil", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 270, "lvl": 54, "node": "Dreamfoil", "yield": 1.8, "vendor": 200},
    {"itemId": 13465, "nameEn": "Mountain Silversage", "icon": "inv_misc_herb_mountainsilversage", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 280, "lvl": 56, "node": "Mountain Silversage", "yield": 1.6, "vendor": 400},
    {"itemId": 13466, "nameEn": "Plaguebloom", "icon": "inv_misc_herb_plaguebloom", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 285, "lvl": 56, "node": "Plaguebloom", "yield": 1.7, "vendor": 350},
    {"itemId": 13467, "nameEn": "Icecap", "icon": "inv_misc_herb_icecap", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 290, "lvl": 57, "node": "Icecap", "yield": 1.6, "vendor": 450},
    {"itemId": 13468, "nameEn": "Black Lotus", "icon": "inv_misc_herb_blacklotus", "prof": "herbalism", "usedBy": ["alchemy"], "skill": 300, "lvl": 58, "node": "Black Lotus", "yield": 1.0, "vendor": 1000, "extraRarity": "very_rare", "extraNote": "Erva lendária de Frascos: respawn longo e disputa extrema nos mapas 55-60; não dependa só dela, colha junto com Folha-de-sonho/Prata-da-montanha."},

    # --- MINING (186) ---
    {"itemId": 2770, "nameEn": "Copper Ore", "icon": "inv_ore_copper_01", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 1, "lvl": 5, "node": "Copper Vein", "yield": 2.4, "vendor": 5},
    {"itemId": 2835, "nameEn": "Rough Stone", "icon": "inv_stone_06", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 1, "lvl": 5, "node": "Copper Vein", "yield": 1.8, "vendor": 2},
    {"itemId": 2771, "nameEn": "Tin Ore", "icon": "inv_ore_tin_01", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 65, "lvl": 15, "node": "Tin Vein", "yield": 2.3, "vendor": 25},
    {"itemId": 2836, "nameEn": "Coarse Stone", "icon": "inv_stone_09", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 65, "lvl": 15, "node": "Tin Vein", "yield": 1.7, "vendor": 15},
    {"itemId": 2775, "nameEn": "Silver Ore", "icon": "inv_stone_16", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 75, "lvl": 18, "node": "Silver Vein", "yield": 2.0, "vendor": 50, "extraRarity": "rare", "extraNote": "Veio raro que compartilha spawn com Estanho e Ferro; colha todo Estanho/Ferro da rota para forçar o respawn de Prata."},
    {"itemId": 2772, "nameEn": "Iron Ore", "icon": "inv_ore_iron_01", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 125, "lvl": 26, "node": "Iron Deposit", "yield": 2.5, "vendor": 50},
    {"itemId": 2838, "nameEn": "Heavy Stone", "icon": "inv_stone_12", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 125, "lvl": 26, "node": "Iron Deposit", "yield": 1.8, "vendor": 60},
    {"itemId": 4278, "nameEn": "Lesser Bloodstone Ore", "icon": "inv_ore_thorium_01", "prof": "mining", "usedBy": ["blacksmithing"], "skill": 75, "lvl": 31, "node": "Lesser Bloodstone Deposit", "yield": 2.4, "vendor": 50, "extraRarity": "uncommon", "extraNote": "Veio exclusivo de Planalto Arathi (caverna Drywhisker) — muito comprado na AH para missão de Angra do Butim!"},
    {"itemId": 1529, "nameEn": "Jade", "icon": "inv_misc_gem_emerald_02", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 125, "lvl": 32, "node": "Iron Deposit", "yield": 0.09, "vendor": 700, "extraRarity": "rare", "extraNote": "Gema extraída ao minerar Depósitos de Ferro e Mithril — usada em Ferraria e Engenharia."},
    {"itemId": 2776, "nameEn": "Gold Ore", "icon": "inv_ore_copper_01", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 155, "lvl": 32, "node": "Gold Vein", "yield": 2.1, "vendor": 100, "extraRarity": "rare", "extraNote": "Veio raro compartilhado com Ferro e Mithril."},
    {"itemId": 3864, "nameEn": "Citrine", "icon": "inv_misc_gem_opal_01", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 175, "lvl": 36, "node": "Mithril Deposit", "yield": 0.09, "vendor": 800, "extraRarity": "rare", "extraNote": "Gema obtida ao minerar Ferro e Mithril — procurada para miras e peças de Ferraria."},
    {"itemId": 3858, "nameEn": "Mithril Ore", "icon": "inv_ore_mithril_02", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 175, "lvl": 38, "node": "Mithril Deposit", "yield": 2.5, "vendor": 100},
    {"itemId": 7912, "nameEn": "Solid Stone", "icon": "inv_stone_10", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 175, "lvl": 38, "node": "Mithril Deposit", "yield": 1.9, "vendor": 100},
    {"itemId": 7909, "nameEn": "Aquamarine", "icon": "inv_misc_gem_crystal_02", "prof": "mining", "usedBy": ["blacksmithing", "engineering", "enchanting"], "skill": 175, "lvl": 40, "node": "Mithril Deposit", "yield": 0.08, "vendor": 1000, "extraRarity": "rare", "extraNote": "Gema valiosa de Depósitos de Mithril — ingrediente chave da Mira Mortal e equipamentos nv 40!"},
    {"itemId": 7911, "nameEn": "Truesilver Ore", "icon": "inv_ore_truesilver_01", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 230, "lvl": 45, "node": "Truesilver Deposit", "yield": 2.0, "vendor": 125, "extraRarity": "rare", "extraNote": "Veio raro compartilhado com Mithril e Tório Pequeno."},
    {"itemId": 7910, "nameEn": "Star Ruby", "icon": "inv_misc_gem_ruby_02", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 230, "lvl": 46, "node": "Truesilver Deposit", "yield": 0.08, "vendor": 1500, "extraRarity": "rare", "extraNote": "Gema rara de Mithril/Veraprata/Tório — usada na Mira de Francoatirador e armaduras nv 45+."},
    {"itemId": 11370, "nameEn": "Dark Iron Ore", "icon": "inv_ore_mithril_01", "prof": "mining", "usedBy": ["blacksmithing"], "skill": 230, "lvl": 50, "node": "Dark Iron Deposit", "yield": 2.8, "vendor": 150, "extraRarity": "rare", "extraNote": "Encontrado em Garganta Abrasadora / Estepes Ardentes e Abismo Rocha Negra; fundição exige a Forja Negra."},
    {"itemId": 10620, "nameEn": "Thorium Ore", "icon": "inv_ore_thorium_02", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 245, "lvl": 52, "node": "Small Thorium Vein", "yield": 2.6, "vendor": 200},
    {"itemId": 12365, "nameEn": "Dense Stone", "icon": "inv_stone_14", "prof": "mining", "usedBy": ["blacksmithing", "engineering"], "skill": 245, "lvl": 52, "node": "Small Thorium Vein", "yield": 2.0, "vendor": 125},
    {"itemId": 12363, "nameEn": "Arcane Crystal", "icon": "inv_misc_gem_topaz_01", "prof": "mining", "usedBy": ["alchemy", "blacksmithing"], "skill": 275, "lvl": 56, "node": "Rich Thorium Vein", "yield": 0.09, "vendor": 1000, "extraRarity": "very_rare", "extraNote": "Gema rara (~3% por batida em Veio de Tório Rico, ~9% por veio completo). Base da Barra de Arcanita!"},

    # --- SKINNING (393) ---
    {"itemId": 2934, "nameEn": "Ruined Leather Scraps", "icon": "inv_misc_pelt_bear_ruined_05", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 1, "lvl": 4, "yield": 1.1, "vendor": 7, "skinTargets": [(1548, 1420), (3099, 1411), (1125, 1426), (822, 1429)]},
    {"itemId": 2318, "nameEn": "Light Leather", "icon": "inv_misc_leatherscrap_03", "prof": "skinning", "usedBy": ["leatherworking", "blacksmithing", "tailoring"], "skill": 1, "lvl": 10, "yield": 1.35, "vendor": 15, "skinTargets": [(3242, 1413), (1778, 1421), (454, 1436), (1188, 1432)]},
    {"itemId": 783, "nameEn": "Light Hide", "icon": "inv_misc_pelt_wolf_ruined_02", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 20, "lvl": 12, "yield": 0.14, "vendor": 50, "extraRarity": "uncommon", "skinTargets": [(3245, 1413), (1923, 1421), (547, 1436)]},
    {"itemId": 2319, "nameEn": "Medium Leather", "icon": "inv_misc_leatherscrap_05", "prof": "skinning", "usedBy": ["leatherworking", "blacksmithing", "engineering"], "skill": 75, "lvl": 22, "yield": 1.3, "vendor": 50, "skinTargets": [(2406, 1424), (2385, 1424), (4127, 1441), (3809, 1440)]},
    {"itemId": 4232, "nameEn": "Medium Hide", "icon": "inv_misc_pelt_boar_ruined_02", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 100, "lvl": 24, "yield": 0.14, "vendor": 100, "extraRarity": "uncommon", "skinTargets": [(2406, 1424), (2407, 1424), (3810, 1440)]},
    {"itemId": 4234, "nameEn": "Heavy Leather", "icon": "inv_misc_leatherscrap_07", "prof": "skinning", "usedBy": ["leatherworking", "blacksmithing", "engineering"], "skill": 150, "lvl": 33, "yield": 1.35, "vendor": 150, "skinTargets": [(682, 1434), (685, 1434), (2560, 1417), (4341, 1445)]},
    {"itemId": 4461, "nameEn": "Raptor Hide", "icon": "inv_misc_pelt_01", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 150, "lvl": 33, "yield": 0.28, "vendor": 300, "extraRarity": "uncommon", "extraNote": "Drop bônus de Raptores (Planalto Arathi, Selva do Espinhaço, Pântano Vadeoso) enquanto você já os esfola para Couro Pesado!"},
    {"itemId": 4235, "nameEn": "Heavy Hide", "icon": "inv_misc_pelt_wolf_ruined_03", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 165, "lvl": 35, "yield": 0.13, "vendor": 200, "extraRarity": "uncommon", "skinTargets": [(684, 1434), (686, 1434), (1085, 1434)]},
    {"itemId": 7392, "nameEn": "Green Whelp Scale", "icon": "inv_misc_monsterscales_03", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 170, "lvl": 35, "yield": 0.28, "vendor": 250, "extraRarity": "uncommon", "extraNote": "Esfolado de Dragonetes Verdes no Pântano das Mágoas — base da famosa Armadura de Dragonete Verde!", "skinTargets": [(740, 1435), (743, 1435)]},
    {"itemId": 7286, "nameEn": "Black Whelp Scale", "icon": "inv_misc_monsterscales_03", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 185, "lvl": 40, "yield": 0.25, "vendor": 250, "extraRarity": "uncommon", "extraNote": "Esfolado de Dragonetes Escaldantes nos Ermos (Badlands) e Pântano Vadeoso + drop simultâneo de Bolsa de Chamas Pequena!", "skinTargets": [(2725, 1418), (4324, 1445)]},
    {"itemId": 8154, "nameEn": "Scorpid Scale", "icon": "inv_misc_monsterscales_02", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 200, "lvl": 41, "yield": 0.35, "vendor": 250, "extraRarity": "uncommon", "skinTargets": [(5422, 1446), (5423, 1446), (5424, 1446)]},
    {"itemId": 8165, "nameEn": "Worn Dragonscale", "icon": "inv_misc_monsterscales_17", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 205, "lvl": 42, "yield": 0.24, "vendor": 375, "extraRarity": "uncommon", "skinTargets": [(743, 1435), (4324, 1445), (2725, 1418)]},
    {"itemId": 4304, "nameEn": "Thick Leather", "icon": "inv_misc_leatherscrap_08", "prof": "skinning", "usedBy": ["leatherworking", "blacksmithing", "tailoring"], "skill": 205, "lvl": 43, "yield": 1.4, "vendor": 300, "skinTargets": [(5268, 1444), (5422, 1446), (2926, 1425), (1085, 1434)]},
    {"itemId": 8368, "nameEn": "Thick Wolfhide", "icon": "inv_misc_pelt_wolf_02", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 210, "lvl": 43, "yield": 0.16, "vendor": 375, "extraRarity": "uncommon", "skinTargets": [(2924, 1425), (8959, 1448)]},
    {"itemId": 8169, "nameEn": "Thick Hide", "icon": "inv_misc_pelt_bear_ruined_02", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 215, "lvl": 45, "yield": 0.13, "vendor": 450, "extraRarity": "uncommon", "skinTargets": [(5268, 1444), (5286, 1444), (2926, 1425)]},
    {"itemId": 15412, "nameEn": "Green Dragonscale", "icon": "inv_misc_monsterscales_11", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 240, "lvl": 48, "yield": 0.22, "vendor": 500, "extraRarity": "rare", "skinTargets": [(743, 1435)]},
    {"itemId": 8170, "nameEn": "Rugged Leather", "icon": "inv_misc_leatherscrap_02", "prof": "skinning", "usedBy": ["leatherworking", "blacksmithing", "tailoring", "engineering"], "skill": 250, "lvl": 52, "yield": 1.45, "vendor": 500, "skinTargets": [(6506, 1449), (7431, 1452), (8959, 1448), (1816, 1422)]},
    {"itemId": 8171, "nameEn": "Rugged Hide", "icon": "inv_misc_pelt_bear_ruined_01", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 260, "lvl": 54, "yield": 0.12, "vendor": 600, "extraRarity": "rare", "skinTargets": [(6506, 1449), (7431, 1452), (8959, 1448)]},
    {"itemId": 6470, "nameEn": "Deviate Scale", "icon": "inv_misc_monsterscales_02", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 75, "lvl": 19, "yield": 0.65, "vendor": 38, "skinTargets": [(3630, 1413), (3632, 1413)]},
    {"itemId": 8167, "nameEn": "Turtle Scale", "icon": "inv_misc_monsterscales_11", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 190, "lvl": 40, "yield": 0.60, "vendor": 325, "skinTargets": [(4396, 1445), (5431, 1446), (2505, 1434)]},
    {"itemId": 15408, "nameEn": "Heavy Scorpid Scale", "icon": "inv_misc_monsterscales_03", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 255, "lvl": 54, "yield": 0.45, "vendor": 350, "skinTargets": [(11735, 1451), (9691, 1428)]},
    {"itemId": 15417, "nameEn": "Devilsaur Leather", "icon": "inv_misc_pelt_03", "prof": "skinning", "usedBy": ["leatherworking"], "skill": 275, "lvl": 55, "yield": 1.0, "vendor": 600, "extraRarity": "very_rare", "extraNote": "Esfolado de Demossauros Elite (nv 54-55) na Cratera Un'Goro. Disputa altíssima, mas é o material mais lucrativo da Couraria!", "skinTargets": [(6498, 1449), (6499, 1449), (6500, 1449)]},

    # --- FISHING (356) ---
    {"itemId": 6358, "nameEn": "Oily Blackmouth", "icon": "inv_misc_monsterhead_04", "prof": "fishing", "usedBy": ["alchemy"], "skill": 50, "lvl": 15, "node": "Oily Blackmouth School", "yield": 1.0, "vendor": 6},
    {"itemId": 6522, "nameEn": "Deviate Fish", "icon": "inv_misc_monsterhead_01", "prof": "fishing", "usedBy": ["cooking", "alchemy"], "skill": 50, "lvl": 15, "node": "School of Deviate Fish", "yield": 1.0, "vendor": 6, "extraNote": "Pescado nos oásis dos Sertões (The Barrens) — base do Delícia de Peixe Anormal (Savory Deviate Delight)!"},
    {"itemId": 6359, "nameEn": "Firefin Snapper", "icon": "inv_misc_monsterhead_01", "prof": "fishing", "usedBy": ["alchemy"], "skill": 100, "lvl": 25, "node": "Firefin Snapper School", "yield": 1.0, "vendor": 6},
    {"itemId": 21071, "nameEn": "Raw Sagefish", "icon": "inv_misc_fish_20", "prof": "fishing", "usedBy": ["cooking"], "skill": 75, "lvl": 20, "node": "Sagefish School", "yield": 1.0, "vendor": 5},
    {"itemId": 8365, "nameEn": "Raw Mithril Head Trout", "icon": "inv_misc_fish_02", "prof": "fishing", "usedBy": ["cooking"], "skill": 150, "lvl": 32, "node": "School of Fish", "yield": 0.70, "vendor": 10},
    {"itemId": 21153, "nameEn": "Raw Greater Sagefish", "icon": "inv_misc_fish_21", "prof": "fishing", "usedBy": ["cooking"], "skill": 175, "lvl": 35, "node": "Greater Sagefish School", "yield": 1.0, "vendor": 12},
    {"itemId": 4603, "nameEn": "Raw Spotted Yellowtail", "icon": "inv_misc_fish_01", "prof": "fishing", "usedBy": ["cooking"], "skill": 205, "lvl": 38, "node": "School of Fish", "yield": 0.65, "vendor": 10},
    {"itemId": 13758, "nameEn": "Raw Redgill", "icon": "inv_misc_fish_06", "prof": "fishing", "usedBy": ["cooking"], "skill": 205, "lvl": 40, "node": "School of Fish", "yield": 0.60, "vendor": 16},
    {"itemId": 13754, "nameEn": "Raw Glossy Mightfish", "icon": "inv_misc_monsterhead_03", "prof": "fishing", "usedBy": ["cooking"], "skill": 225, "lvl": 43, "node": "School of Fish", "yield": 0.45, "vendor": 20, "extraRarity": "uncommon", "extraNote": "Pescado na costa de Tanaris e Azshara — assa em Filé de Parrudo (+10 Vigor)!"},
    {"itemId": 13422, "nameEn": "Stonescale Eel", "icon": "inv_misc_fish_11", "prof": "fishing", "usedBy": ["alchemy"], "skill": 225, "lvl": 45, "node": "Stonescale Eel Swarm", "yield": 1.0, "vendor": 30, "extraRarity": "uncommon", "extraNote": "Ingrediente obrigatório de Frasco dos Titãs e Poção de Escudo Pétreo Maior — excelente ouro/hora sem combate!"},
    {"itemId": 13756, "nameEn": "Raw Summer Bass", "icon": "inv_misc_fish_03", "prof": "fishing", "usedBy": ["cooking"], "skill": 240, "lvl": 46, "node": "School of Fish", "yield": 0.42, "vendor": 20, "extraRarity": "uncommon"},
    {"itemId": 13760, "nameEn": "Raw Sunscale Salmon", "icon": "inv_misc_fish_19", "prof": "fishing", "usedBy": ["cooking"], "skill": 245, "lvl": 47, "node": "School of Fish", "yield": 0.48, "vendor": 25, "extraRarity": "uncommon", "extraNote": "Pescado durante o dia em Feralas e Cratera Un'Goro — base do Salmão Escama-de-sol Escalfado (+6 Vida/5s)!"},
    {"itemId": 13759, "nameEn": "Raw Nightfin Snapper", "icon": "inv_misc_fish_23", "prof": "fishing", "usedBy": ["cooking"], "skill": 250, "lvl": 48, "node": "School of Fish", "yield": 0.45, "vendor": 30, "extraRarity": "uncommon", "extraNote": "Pescado em águas doces nv 45+ (Feralas, Selva Maleva, Moonglade) — melhor pico de pesca entre meia-noite e 6h!"},
    {"itemId": 13755, "nameEn": "Winter Squid", "icon": "inv_misc_fish_13", "prof": "fishing", "usedBy": ["cooking"], "skill": 250, "lvl": 48, "node": "School of Fish", "yield": 0.35, "vendor": 30, "extraRarity": "rare", "extraNote": "Pescado na Baía das Tempestades (Azshara) e Tanaris — base da Lula Grelhada (+10 Agilidade para Ladinos/Caçadores)!"},

    # --- TAILORING & FIRST AID (Direct Cloth, Silk & Venom Drops from Mobs) ---
    {"itemId": 2589, "nameEn": "Linen Cloth", "icon": "inv_fabric_linen_01", "prof": "tailoring", "usedBy": ["tailoring", "first-aid", "blacksmithing"], "skill": 1, "lvl": 8, "yield": 0.75, "vendor": 13},
    {"itemId": 2592, "nameEn": "Wool Cloth", "icon": "inv_fabric_wool_01", "prof": "tailoring", "usedBy": ["tailoring", "first-aid", "engineering"], "skill": 75, "lvl": 20, "yield": 0.65, "vendor": 33},
    {"itemId": 4306, "nameEn": "Silk Cloth", "icon": "inv_fabric_silk_01", "prof": "tailoring", "usedBy": ["tailoring", "first-aid", "leatherworking"], "skill": 125, "lvl": 30, "yield": 0.72, "vendor": 150},
    {"itemId": 1288, "nameEn": "Large Venom Sac", "icon": "inv_misc_organ_04", "prof": "first-aid", "usedBy": ["first-aid", "alchemy"], "skill": 130, "lvl": 32, "yield": 0.24, "vendor": 135, "extraRarity": "uncommon", "extraNote": "Drop direto de aranhas e escorpídeos nv 28-44 — vira Antiveneno Forte para PvP e masmorras!"},
    {"itemId": 4337, "nameEn": "Thick Spider's Silk", "icon": "spell_nature_web", "prof": "tailoring", "usedBy": ["tailoring", "leatherworking"], "skill": 185, "lvl": 38, "yield": 0.10, "vendor": 500, "extraRarity": "uncommon"},
    {"itemId": 10285, "nameEn": "Shadow Silk", "icon": "spell_nature_web", "prof": "tailoring", "usedBy": ["tailoring", "leatherworking"], "skill": 215, "lvl": 39, "yield": 0.14, "vendor": 625, "extraRarity": "uncommon", "extraNote": "Drop de aranhas de caverna nv 35-45 (Pântano Vadeoso, Ermos, Garganta Abrasadora) — base do set Umbratrama (Shadoweave)!"},
    {"itemId": 4338, "nameEn": "Mageweave Cloth", "icon": "inv_fabric_mageweave_01", "prof": "tailoring", "usedBy": ["tailoring", "first-aid", "engineering"], "skill": 205, "lvl": 42, "yield": 0.75, "vendor": 250},
    {"itemId": 19441, "nameEn": "Huge Venom Sac", "icon": "inv_misc_organ_01", "prof": "first-aid", "usedBy": ["first-aid"], "skill": 250, "lvl": 48, "yield": 0.22, "vendor": 250, "extraRarity": "uncommon", "extraNote": "Drop de aranhas/escorpídeos nv 46-55 — base do Antiveneno Poderoso!"},
    {"itemId": 14047, "nameEn": "Runecloth", "icon": "inv_fabric_purplefire_01", "prof": "tailoring", "usedBy": ["tailoring", "first-aid"], "skill": 250, "lvl": 52, "yield": 0.85, "vendor": 400},
    {"itemId": 14256, "nameEn": "Felcloth", "icon": "inv_fabric_felrag", "prof": "tailoring", "usedBy": ["tailoring"], "skill": 260, "lvl": 53, "yield": 0.06, "vendor": 800, "extraRarity": "rare", "extraNote": "Drop direto (~5-7%) de Sátiros em Selva Maleva (Felwood) e Azshara + Pano Rúnico ao mesmo tempo — base do Tecido Lunar!"},
    {"itemId": 3182, "nameEn": "Spider's Silk", "icon": "spell_nature_web", "prof": "tailoring", "usedBy": ["tailoring", "leatherworking"], "skill": 95, "lvl": 22, "yield": 0.12, "vendor": 250, "extraRarity": "uncommon"},
    {"itemId": 14227, "nameEn": "Ironweb Spider Silk", "icon": "spell_nature_web", "prof": "tailoring", "usedBy": ["tailoring", "leatherworking"], "skill": 265, "lvl": 52, "yield": 0.11, "vendor": 750, "extraRarity": "rare"},

    # --- COOKING (Direct Meat / Egg / Clam Drops from Beasts) ---
    {"itemId": 2672, "nameEn": "Stringy Wolf Meat", "icon": "inv_misc_food_14", "prof": "cooking", "usedBy": ["cooking"], "skill": 1, "lvl": 6, "yield": 0.65, "vendor": 4},
    {"itemId": 769, "nameEn": "Chunk of Boar Meat", "icon": "inv_misc_food_14", "prof": "cooking", "usedBy": ["cooking"], "skill": 1, "lvl": 6, "yield": 0.65, "vendor": 4},
    {"itemId": 6889, "nameEn": "Small Egg", "icon": "inv_egg_01", "prof": "cooking", "usedBy": ["cooking"], "skill": 1, "lvl": 10, "yield": 0.70, "vendor": 4},
    {"itemId": 3173, "nameEn": "Bear Meat", "icon": "inv_misc_food_14", "prof": "cooking", "usedBy": ["cooking"], "skill": 60, "lvl": 15, "yield": 0.55, "vendor": 20},
    {"itemId": 3685, "nameEn": "Raptor Egg", "icon": "inv_egg_03", "prof": "cooking", "usedBy": ["cooking"], "skill": 130, "lvl": 25, "yield": 0.35, "vendor": 45},
    {"itemId": 3712, "nameEn": "Turtle Meat", "icon": "inv_misc_food_70", "prof": "cooking", "usedBy": ["cooking"], "skill": 175, "lvl": 31, "yield": 0.52, "vendor": 62},
    {"itemId": 3404, "nameEn": "Buzzard Wing", "icon": "inv_misc_monsterclaw_02", "prof": "cooking", "usedBy": ["cooking"], "skill": 175, "lvl": 34, "yield": 0.42, "vendor": 62, "extraNote": "Drop de Urubus nos Ermos (Badlands), Arathi e Desolação — procurado para missão e Asa de Urubu na Brasa!"},
    {"itemId": 12202, "nameEn": "Tiger Meat", "icon": "inv_misc_food_14", "prof": "cooking", "usedBy": ["cooking"], "skill": 175, "lvl": 34, "yield": 0.52, "vendor": 87},
    {"itemId": 12037, "nameEn": "Mystery Meat", "icon": "inv_misc_food_67", "prof": "cooking", "usedBy": ["cooking"], "skill": 175, "lvl": 35, "yield": 0.45, "vendor": 87},
    {"itemId": 12184, "nameEn": "Raptor Flesh", "icon": "inv_misc_food_14", "prof": "cooking", "usedBy": ["cooking"], "skill": 175, "lvl": 36, "yield": 0.45, "vendor": 87},
    {"itemId": 7973, "nameEn": "Big-mouth Clam", "icon": "inv_misc_shell_02", "prof": "cooking", "usedBy": ["cooking"], "skill": 200, "lvl": 38, "yield": 0.48, "vendor": 42, "extraNote": "Drop de Tartarugas e Nagas nv 35-48: abre em Carne de Marisco Picante (+chance de Pérola Dourada valiosíssima)!"},
    {"itemId": 12203, "nameEn": "Red Wolf Meat", "icon": "inv_misc_food_14", "prof": "cooking", "usedBy": ["cooking"], "skill": 225, "lvl": 43, "yield": 0.50, "vendor": 87},
    {"itemId": 12207, "nameEn": "Giant Egg", "icon": "inv_egg_03", "prof": "cooking", "usedBy": ["cooking"], "skill": 225, "lvl": 44, "yield": 0.45, "vendor": 100},
    {"itemId": 12208, "nameEn": "Tender Wolf Meat", "icon": "inv_misc_food_14", "prof": "cooking", "usedBy": ["cooking"], "skill": 225, "lvl": 48, "yield": 0.38, "vendor": 125},
    {"itemId": 20424, "nameEn": "Sandworm Meat", "icon": "inv_misc_food_51", "prof": "cooking", "usedBy": ["cooking"], "skill": 285, "lvl": 57, "yield": 0.28, "vendor": 125, "extraRarity": "uncommon", "extraNote": "Drop de Vermes de Silithus para Bolinhos Defumados do Deserto (+20 Força) — comida BiS de guerreiros e ladinos!"},

    # --- ELEMENTALS & ALCHEMY/BLACKSMITHING/ENGINEERING DIRECT DROPS ---
    {"itemId": 4402, "nameEn": "Small Flame Sac", "icon": "inv_misc_organ_06", "prof": "alchemy", "usedBy": ["alchemy", "cooking"], "skill": 165, "lvl": 35, "yield": 0.26, "vendor": 250, "extraRarity": "uncommon", "extraNote": "Drop excelente de Dragonetes nv 34-44 (Ermos, Pântano das Mágoas, Pântano Vadeoso) — usado em Poção de Proteção contra Fogo e Chili Bafo de Dragão!"},
    {"itemId": 7068, "nameEn": "Elemental Fire", "icon": "spell_fire_fire", "prof": "alchemy", "usedBy": ["alchemy", "blacksmithing", "engineering"], "skill": 190, "lvl": 39, "yield": 0.16, "vendor": 400, "extraRarity": "uncommon", "extraNote": "Drop direto de Elementais de Fogo (Ermos, Arathi, Un'Goro) — altíssimo valor para Poção de Proteção contra Fogo Maior!"},
    {"itemId": 7077, "nameEn": "Heart of Fire", "icon": "spell_fire_lavaspawn", "prof": "alchemy", "usedBy": ["alchemy", "tailoring", "blacksmithing"], "skill": 200, "lvl": 39, "yield": 0.14, "vendor": 400, "extraRarity": "uncommon", "extraNote": "Drop de Elementais de Fogo nv 38-50 — Alquimistas transmutam 1 Coração de Fogo em 3 Fogos Elementais!"},
    {"itemId": 7067, "nameEn": "Elemental Earth", "icon": "inv_ore_iron_01", "prof": "alchemy", "usedBy": ["alchemy", "blacksmithing"], "skill": 175, "lvl": 39, "yield": 0.16, "vendor": 400, "extraRarity": "uncommon", "extraNote": "Drop direto de Elementais de Rocha (Ermos / Arathi) — usado em Poção Restauradora, Proteção contra Natureza e Pedra de Afiar Elemental!"},
    {"itemId": 7075, "nameEn": "Core of Earth", "icon": "inv_stone_05", "prof": "alchemy", "usedBy": ["blacksmithing", "engineering"], "skill": 175, "lvl": 39, "yield": 0.18, "vendor": 400, "extraRarity": "uncommon"},
    {"itemId": 7070, "nameEn": "Elemental Water", "icon": "inv_potion_03", "prof": "alchemy", "usedBy": ["alchemy"], "skill": 175, "lvl": 39, "yield": 0.14, "vendor": 400, "extraRarity": "uncommon"},
    {"itemId": 7079, "nameEn": "Globe of Water", "icon": "inv_misc_orb_01", "prof": "alchemy", "usedBy": ["alchemy", "tailoring"], "skill": 185, "lvl": 39, "yield": 0.16, "vendor": 400, "extraRarity": "uncommon"},
    {"itemId": 7081, "nameEn": "Breath of Wind", "icon": "spell_nature_cyclone", "prof": "alchemy", "usedBy": ["alchemy", "leatherworking"], "skill": 195, "lvl": 40, "yield": 0.15, "vendor": 400, "extraRarity": "uncommon"},
    {"itemId": 10286, "nameEn": "Heart of the Wild", "icon": "inv_misc_herb_08", "prof": "alchemy", "usedBy": ["tailoring", "alchemy", "leatherworking"], "skill": 215, "lvl": 43, "yield": 0.18, "vendor": 400, "extraRarity": "uncommon", "extraNote": "Drop de Elementais de Planta/Lodo em Feralas, Pântano das Mágoas e Un'Goro — usado em Tecido Onírico!"},
    {"itemId": 7076, "nameEn": "Essence of Earth", "icon": "spell_nature_strengthofearthtotem02", "prof": "alchemy", "usedBy": ["alchemy", "blacksmithing", "leatherworking"], "skill": 250, "lvl": 54, "yield": 0.08, "vendor": 400, "extraRarity": "rare"},
    {"itemId": 7078, "nameEn": "Essence of Fire", "icon": "spell_fire_volcano", "prof": "alchemy", "usedBy": ["alchemy", "blacksmithing", "tailoring"], "skill": 250, "lvl": 55, "yield": 0.09, "vendor": 400, "extraRarity": "rare"},
    {"itemId": 7080, "nameEn": "Essence of Water", "icon": "spell_nature_acid_01", "prof": "alchemy", "usedBy": ["alchemy", "tailoring", "leatherworking"], "skill": 250, "lvl": 55, "yield": 0.08, "vendor": 400, "extraRarity": "rare"},
    {"itemId": 7082, "nameEn": "Essence of Air", "icon": "spell_nature_earthbind", "prof": "alchemy", "usedBy": ["alchemy", "tailoring", "enchanting"], "skill": 250, "lvl": 56, "yield": 0.08, "vendor": 400, "extraRarity": "rare"},
    {"itemId": 12808, "nameEn": "Essence of Undeath", "icon": "spell_shadow_shadetruesight", "prof": "alchemy", "usedBy": ["alchemy", "enchanting"], "skill": 250, "lvl": 55, "yield": 0.06, "vendor": 400, "extraRarity": "rare"},

    # --- ENCHANTING (Direct Disenchant / Materials) ---
    {"itemId": 10940, "nameEn": "Strange Dust", "icon": "inv_enchant_duststrange", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 1, "lvl": 10, "yield": 1.5, "vendor": 0, "extraNote": "Obtido desencantando armaduras verdes nv 5-20 (ou craftadas baratas de Alfaiataria/Couraria)."},
    {"itemId": 10938, "nameEn": "Lesser Magic Essence", "icon": "inv_enchant_essencemagicsmall", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 10, "lvl": 10, "yield": 1.2, "vendor": 0, "extraNote": "Desencantado de armas verdes nv 5-15 — excelente para craftar Varinha Mágica Menor!"},
    {"itemId": 10939, "nameEn": "Greater Magic Essence", "icon": "inv_enchant_essencemagiclarge", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 50, "lvl": 16, "yield": 1.2, "vendor": 0, "extraNote": "Desencantado de armas verdes nv 16-20 — usado na Varinha Mágica Maior!"},
    {"itemId": 11083, "nameEn": "Soul Dust", "icon": "inv_enchant_dustsoul", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 75, "lvl": 24, "yield": 1.6, "vendor": 0, "extraNote": "Desencantado de armaduras verdes nv 21-30."},
    {"itemId": 11134, "nameEn": "Lesser Mystic Essence", "icon": "inv_enchant_essencemysticalsmall", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 125, "lvl": 30, "yield": 1.25, "vendor": 0, "extraNote": "Desencantado de armas/armaduras verdes nv 26-35 — base da Varinha Mística Menor!"},
    {"itemId": 11137, "nameEn": "Vision Dust", "icon": "inv_enchant_dustvision", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 150, "lvl": 34, "yield": 1.7, "vendor": 0, "extraNote": "Desencantado de armaduras verdes nv 31-40 (ex.: Colete de Seda Carmesim / Máscara de Bandido Branca)."},
    {"itemId": 11135, "nameEn": "Greater Mystic Essence", "icon": "inv_enchant_essencemysticallarge", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 150, "lvl": 35, "yield": 1.2, "vendor": 0, "extraNote": "Desencantado de armas verdes nv 31-38 — base da Varinha Mística Maior!"},
    {"itemId": 11139, "nameEn": "Large Glowing Shard", "icon": "inv_enchant_shardglowinglarge", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 165, "lvl": 36, "yield": 0.9, "vendor": 0, "extraRarity": "uncommon", "extraNote": "Desencantado de itens azuis nv 31-38 de masmorras (Monastério Escarlate / Uldaman)."},
    {"itemId": 11174, "nameEn": "Lesser Nether Essence", "icon": "inv_enchant_essencenethersmall", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 190, "lvl": 40, "yield": 1.25, "vendor": 0, "extraNote": "Desencantado de verdes nv 36-44 — muito usado em encantamentos de Agilidade/Força!"},
    {"itemId": 11176, "nameEn": "Dream Dust", "icon": "inv_enchant_dustdream", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 215, "lvl": 44, "yield": 1.8, "vendor": 0, "extraNote": "Desencantado de armaduras verdes nv 41-50 (ex.: Bandana de Tecido Mágico Preta / Túnica da Paisagem Noturna)."},
    {"itemId": 11175, "nameEn": "Greater Nether Essence", "icon": "inv_enchant_essencenetherlarge", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 220, "lvl": 45, "yield": 1.2, "vendor": 0, "extraNote": "Desencantado de armas verdes nv 41-48 — alta procura para encantamentos de luvas e botas!"},
    {"itemId": 11178, "nameEn": "Large Radiant Shard", "icon": "inv_enchant_shardradiantlarge", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 235, "lvl": 47, "yield": 0.9, "vendor": 0, "extraRarity": "rare", "extraNote": "Desencantado de itens azuis nv 41-50 (Zul'Farrak / Maraudon) — usado em Demônio Ardente (Fiery Weapon)!"},
    {"itemId": 16204, "nameEn": "Illusion Dust", "icon": "inv_enchant_dustillusion", "prof": "enchanting", "usedBy": ["enchanting"], "skill": 265, "lvl": 52, "yield": 2.0, "vendor": 0, "extraNote": "Desencantado de armaduras verdes nv 51-60 (ex.: Bandana de Pano Rúnico)."},
]

# High-demand & direct-conversion recipes across all 12 professions (supplements Polestar_Guides recipes)
CURATED_RECIPES: list[dict[str, Any]] = [
    # --- MINING SMELTING (Direct Ore -> Bar) ---
    {"spellId": 2657, "itemId": 2840, "nameEn": "Copper Bar", "icon": "inv_ingot_02", "prof": "mining", "skill": 1, "out": 1, "sec": 3, "vendor": 10, "demand": "high", "note": "Fundição direta na forja: 1 Minério de Cobre -> 1 Barra de Cobre.", "reagents": [(2770, "Copper Ore", 1)]},
    {"spellId": 2659, "itemId": 2841, "nameEn": "Bronze Bar", "icon": "inv_ingot_bronze", "prof": "mining", "skill": 65, "out": 2, "sec": 3, "vendor": 50, "demand": "high", "note": "Fundição lucrativa: 1 Barra de Cobre + 1 Minério de Estanho (fundido) geram 2 Barras de Bronze!", "reagents": [(2770, "Copper Ore", 1), (2771, "Tin Ore", 1)]},
    {"spellId": 2658, "itemId": 2842, "nameEn": "Silver Bar", "icon": "inv_ingot_01", "prof": "mining", "skill": 75, "out": 1, "sec": 3, "vendor": 100, "demand": "medium", "note": "Fundição direta de Minério de Prata em Barra de Prata.", "reagents": [(2775, "Silver Ore", 1)]},
    {"spellId": 3307, "itemId": 3575, "nameEn": "Iron Bar", "icon": "inv_ingot_iron", "prof": "mining", "skill": 125, "out": 1, "sec": 3, "vendor": 100, "demand": "high", "note": "Fundição direta: 1 Minério de Ferro -> 1 Barra de Ferro.", "reagents": [(2772, "Iron Ore", 1)]},
    {"spellId": 3569, "itemId": 3859, "nameEn": "Steel Bar", "icon": "inv_ingot_steel", "prof": "mining", "skill": 165, "out": 1, "sec": 3, "vendor": 150, "demand": "high", "note": "1 Barra de Ferro + 1 Carvão (5s no NPC) -> Barra de Aço, muito procurada por Ferreiros e Engenheiros.", "reagents": [(2772, "Iron Ore", 1), (3857, "Coal", 1)]},
    {"spellId": 3308, "itemId": 3577, "nameEn": "Gold Bar", "icon": "inv_ingot_03", "prof": "mining", "skill": 155, "out": 1, "sec": 3, "vendor": 600, "demand": "medium", "note": "Fundição direta de Minério de Ouro (piso mínimo de 6s no NPC!).", "reagents": [(2776, "Gold Ore", 1)]},
    {"spellId": 10097, "itemId": 3860, "nameEn": "Mithril Bar", "icon": "inv_ingot_06", "prof": "mining", "skill": 175, "out": 1, "sec": 3, "vendor": 180, "demand": "high", "note": "Fundição direta: 1 Minério de Mithril -> 1 Barra de Mithril.", "reagents": [(3858, "Mithril Ore", 1)]},
    {"spellId": 10098, "itemId": 6037, "nameEn": "Truesilver Bar", "icon": "inv_ingot_08", "prof": "mining", "skill": 230, "out": 1, "sec": 3, "vendor": 250, "demand": "medium", "note": "Fundição direta: 1 Minério de Veraprata -> 1 Barra de Veraprata.", "reagents": [(7911, "Truesilver Ore", 1)]},
    {"spellId": 14891, "itemId": 11371, "nameEn": "Dark Iron Bar", "icon": "inv_ingot_mithril", "prof": "mining", "skill": 230, "out": 1, "sec": 5, "vendor": 350, "demand": "high", "note": "8 Minérios de Ferro Negro na Forja Negra -> 1 Barra de Ferro Negro (margem alta por exigir ida à Forja Negra).", "reagents": [(11370, "Dark Iron Ore", 8)]},
    {"spellId": 16153, "itemId": 12359, "nameEn": "Thorium Bar", "icon": "inv_ingot_07", "prof": "mining", "skill": 250, "out": 1, "sec": 3, "vendor": 300, "demand": "high", "note": "Fundição direta: 1 Minério de Tório -> 1 Barra de Tório.", "reagents": [(10620, "Thorium Ore", 1)]},

    # --- LEATHERWORKING (165) ---
    {"spellId": 2881, "itemId": 2319, "nameEn": "Medium Leather", "icon": "inv_misc_leatherscrap_05", "prof": "leatherworking", "skill": 100, "out": 1, "sec": 2, "vendor": 50, "demand": "high", "note": "Conversão direta: 4 Couros Leves -> 1 Couro Médio (compensa quando Couro Médio vale > 4x Couro Leve).", "reagents": [(2318, "Light Leather", 4)]},
    {"spellId": 2149, "itemId": 2304, "nameEn": "Light Armor Kit", "icon": "inv_misc_armorkit_17", "prof": "leatherworking", "skill": 1, "out": 1, "sec": 3, "vendor": 15, "demand": "medium", "note": "1 Couro Leve -> Kit de Armadura Leve (+8 Armadura).", "reagents": [(2318, "Light Leather", 1)]},
    {"spellId": 3816, "itemId": 4231, "nameEn": "Cured Light Hide", "icon": "inv_misc_pelt_wolf_01", "prof": "leatherworking", "skill": 35, "out": 1, "sec": 3, "vendor": 90, "demand": "medium", "note": "Pelego Leve + Sal (50c NPC) -> Pelego Leve Curado.", "reagents": [(783, "Light Hide", 1), (4289, "Salt", 1)]},
    {"spellId": 9065, "itemId": 2312, "nameEn": "Fine Leather Gloves", "icon": "inv_gauntlets_05", "prof": "leatherworking", "skill": 75, "out": 1, "sec": 5, "vendor": 250, "demand": "medium", "note": "Item verde nv 10 procurado para desencantar (Essência/Pó Estranho) ou uso.", "reagents": [(2318, "Light Leather", 4), (2320, "Coarse Thread", 2)]},
    {"spellId": 2163, "itemId": 2311, "nameEn": "White Leather Jerkin", "icon": "inv_shirt_white_01", "prof": "leatherworking", "skill": 60, "out": 1, "sec": 5, "vendor": 350, "demand": "low", "note": "Peitoral verde para leveling/desencantamento.", "reagents": [(2318, "Light Leather", 8), (2320, "Coarse Thread", 2), (2324, "Bleach", 1)]},
    {"spellId": 3763, "itemId": 4247, "nameEn": "Fine Leather Belt", "icon": "inv_belt_04", "prof": "leatherworking", "skill": 80, "out": 1, "sec": 5, "vendor": 280, "demand": "high", "note": "Necessário para criar Cinto do Povo da Colina / Barbaric Belt.", "reagents": [(2318, "Light Leather", 6), (2320, "Coarse Thread", 2)]},
    {"spellId": 2165, "itemId": 2313, "nameEn": "Medium Armor Kit", "icon": "inv_misc_armorkit_02", "prof": "leatherworking", "skill": 100, "out": 1, "sec": 4, "vendor": 150, "demand": "medium", "note": "4 Couros Médios + Fio Grossa -> Kit de Armadura Média (+16 Armadura).", "reagents": [(2319, "Medium Leather", 4), (2320, "Coarse Thread", 1)]},
    {"spellId": 3817, "itemId": 4233, "nameEn": "Cured Medium Hide", "icon": "inv_misc_pelt_bear_02", "prof": "leatherworking", "skill": 100, "out": 1, "sec": 4, "vendor": 200, "demand": "medium", "note": "Pelego Médio + Sal -> Pelego Médio Curado.", "reagents": [(4232, "Medium Hide", 1), (4289, "Salt", 1)]},
    {"spellId": 7954, "itemId": 6468, "nameEn": "Deviate Scale Belt", "icon": "inv_belt_09", "prof": "leatherworking", "skill": 115, "out": 1, "sec": 6, "vendor": 550, "demand": "high", "note": "Cinto twink/leveling muito forte (+Agilidade/+Vigor) feito com Escama Anormal!", "reagents": [(6470, "Deviate Scale", 10), (2321, "Fine Thread", 2)]},
    {"spellId": 3766, "itemId": 4249, "nameEn": "Dark Leather Belt", "icon": "inv_belt_03", "prof": "leatherworking", "skill": 125, "out": 1, "sec": 5, "vendor": 450, "demand": "medium", "note": "Usa Pelego Médio Curado; frequentemente vendido acima do custo na AH.", "reagents": [(4232, "Medium Hide", 1), (4289, "Salt", 1), (2321, "Fine Thread", 2), (4340, "Gray Dye", 1)]},
    {"spellId": 3780, "itemId": 4265, "nameEn": "Heavy Armor Kit", "icon": "inv_misc_armorkit_16", "prof": "leatherworking", "skill": 150, "out": 1, "sec": 5, "vendor": 450, "demand": "medium", "note": "5 Couros Pesados -> Kit de Armadura Pesada (+24 Armadura).", "reagents": [(4234, "Heavy Leather", 5), (2321, "Fine Thread", 1)]},
    {"spellId": 20648, "itemId": 4234, "nameEn": "Heavy Leather", "icon": "inv_misc_leatherscrap_07", "prof": "leatherworking", "skill": 150, "out": 1, "sec": 2, "vendor": 150, "demand": "high", "note": "Conversão direta: 5 Couros Médios -> 1 Couro Pesado (ótimo flip quando Couro Médio está barato na AH!).", "reagents": [(2319, "Medium Leather", 5)]},
    {"spellId": 3818, "itemId": 4236, "nameEn": "Cured Heavy Hide", "icon": "inv_misc_pelt_wolf_02", "prof": "leatherworking", "skill": 150, "out": 1, "sec": 5, "vendor": 500, "demand": "high", "note": "Pelego Pesado + 3 Sais -> Pelego Pesado Curado (usado em missões e receitas de Ferraria/Couraria).", "reagents": [(4235, "Heavy Hide", 1), (4289, "Salt", 3)]},
    {"spellId": 4096, "itemId": 4455, "nameEn": "Raptor Hide Harness", "icon": "inv_chest_leather_04", "prof": "leatherworking", "skill": 165, "out": 1, "sec": 6, "vendor": 3500, "demand": "medium", "note": "Peitoral nv 28 (+Vigor) usando Pelego de Raptor + Couro Pesado.", "reagents": [(4461, "Raptor Hide", 6), (4234, "Heavy Leather", 4), (2321, "Fine Thread", 2)]},
    {"spellId": 4097, "itemId": 4456, "nameEn": "Raptor Hide Belt", "icon": "inv_belt_02", "prof": "leatherworking", "skill": 165, "out": 1, "sec": 6, "vendor": 2800, "demand": "medium", "note": "Cinto nv 28 usando Pelego de Raptor + Couro Pesado.", "reagents": [(4461, "Raptor Hide", 4), (4234, "Heavy Leather", 4), (2321, "Fine Thread", 2)]},
    {"spellId": 9145, "itemId": 7375, "nameEn": "Green Whelp Armor", "icon": "inv_chest_chain_09", "prof": "leatherworking", "skill": 175, "out": 1, "sec": 8, "vendor": 4800, "demand": "medium", "note": "Peitoral PvP famoso (adormece atacantes corpo a corpo!) — excelente margem na AH.", "reagents": [(7392, "Green Whelp Scale", 4), (4234, "Heavy Leather", 10), (2321, "Fine Thread", 2)]},
    {"spellId": 6661, "itemId": 5964, "nameEn": "Barbaric Shoulders", "icon": "inv_shoulder_08", "prof": "leatherworking", "skill": 175, "out": 1, "sec": 7, "vendor": 4200, "demand": "medium", "note": "Ombreira de couro nv 30 — primeira ombreira acessível para muitas classes físicas!", "reagents": [(4234, "Heavy Leather", 8), (4235, "Heavy Hide", 1), (4289, "Salt", 3), (2321, "Fine Thread", 2)]},
    {"spellId": 3776, "itemId": 5966, "nameEn": "Guardian Gloves", "icon": "inv_gauntlets_05", "prof": "leatherworking", "skill": 190, "out": 1, "sec": 6, "vendor": 3800, "demand": "medium", "note": "Luvas verdes nv 33 boas para desencantar ou vender.", "reagents": [(4234, "Heavy Leather", 4), (4235, "Heavy Hide", 1), (4289, "Salt", 3), (4291, "Silken Thread", 1)]},
    {"spellId": 9195, "itemId": 7386, "nameEn": "Green Whelp Bracers", "icon": "inv_bracer_03", "prof": "leatherworking", "skill": 190, "out": 1, "sec": 7, "vendor": 4100, "demand": "medium", "note": "Braçadeiras de Escama de Dragonete Verde (+Espírito/Agilidade).", "reagents": [(7392, "Green Whelp Scale", 6), (4234, "Heavy Leather", 8), (4291, "Silken Thread", 2)]},
    {"spellId": 9196, "itemId": 7387, "nameEn": "Dusky Belt", "icon": "inv_belt_06", "prof": "leatherworking", "skill": 195, "out": 1, "sec": 7, "vendor": 4600, "demand": "medium", "note": "Cinto nv 34 (+Agilidade/+Vigor) muito procurado por Ladinos e Caçadores upando.", "reagents": [(4234, "Heavy Leather", 10), (4306, "Silk Cloth", 8), (2325, "Black Dye", 2)]},
    {"spellId": 20649, "itemId": 4304, "nameEn": "Thick Leather", "icon": "inv_misc_leatherscrap_08", "prof": "leatherworking", "skill": 200, "out": 1, "sec": 2, "vendor": 300, "demand": "high", "note": "Conversão direta: 6 Couros Pesados -> 1 Couro Grosso.", "reagents": [(4234, "Heavy Leather", 6)]},
    {"spellId": 10499, "itemId": 8173, "nameEn": "Thick Armor Kit", "icon": "inv_misc_armorkit_07", "prof": "leatherworking", "skill": 200, "out": 1, "sec": 5, "vendor": 750, "demand": "medium", "note": "5 Couros Grossos + Fio de Seda -> Kit de Armadura Grossa (+32 Armadura).", "reagents": [(4304, "Thick Leather", 5), (4291, "Silken Thread", 1)]},
    {"spellId": 10507, "itemId": 8176, "nameEn": "Nightscape Headband", "icon": "inv_misc_bandana_03", "prof": "leatherworking", "skill": 205, "out": 1, "sec": 8, "vendor": 9164, "demand": "high", "note": "Clássico shuffle de Couraria: 5 Couros Grossos + 2 Fios de Seda -> vende por ~91s no NPC ou desencanta em Pó da Visão!", "reagents": [(4304, "Thick Leather", 5), (4291, "Silken Thread", 2)]},
    {"spellId": 10509, "itemId": 8175, "nameEn": "Nightscape Tunic", "icon": "inv_chest_leather_03", "prof": "leatherworking", "skill": 205, "out": 1, "sec": 8, "vendor": 11520, "demand": "high", "note": "7 Couros Grossos + 2 Fios de Seda -> vende direto no NPC (~1g 15s) ou na AH!", "reagents": [(4304, "Thick Leather", 7), (4291, "Silken Thread", 2)]},
    {"spellId": 10511, "itemId": 8189, "nameEn": "Turtle Scale Breastplate", "icon": "inv_chest_chain_12", "prof": "leatherworking", "skill": 210, "out": 1, "sec": 8, "vendor": 11800, "demand": "medium", "note": "Peitoral de malha nv 37 usando Escamas de Tartaruga + Couro Grosso.", "reagents": [(4304, "Thick Leather", 6), (8167, "Turtle Scale", 12), (8343, "Heavy Silken Thread", 1)]},
    {"spellId": 10516, "itemId": 8187, "nameEn": "Turtle Scale Gloves", "icon": "inv_gauntlets_05", "prof": "leatherworking", "skill": 210, "out": 1, "sec": 8, "vendor": 8900, "demand": "medium", "note": "Luvas de Escama de Tartaruga — necessárias também em missões de Couraria!", "reagents": [(4304, "Thick Leather", 6), (8167, "Turtle Scale", 8), (8343, "Heavy Silken Thread", 1)]},
    {"spellId": 10525, "itemId": 8203, "nameEn": "Tough Scorpid Breastplate", "icon": "inv_chest_leather_08", "prof": "leatherworking", "skill": 220, "out": 1, "sec": 8, "vendor": 13200, "demand": "medium", "note": "Usa Escamas de Escorpídeo de Tanaris + Couro Grosso.", "reagents": [(4304, "Thick Leather", 12), (8154, "Scorpid Scale", 12), (4291, "Silken Thread", 4)]},
    {"spellId": 10552, "itemId": 8191, "nameEn": "Turtle Scale Helm", "icon": "inv_helmet_40", "prof": "leatherworking", "skill": 230, "out": 1, "sec": 9, "vendor": 15400, "demand": "medium", "note": "Elmo de Escama de Tartaruga nv 41 — boa venda no NPC/AH.", "reagents": [(4304, "Thick Leather", 14), (8167, "Turtle Scale", 24), (8343, "Heavy Silken Thread", 1)]},
    {"spellId": 10548, "itemId": 8193, "nameEn": "Nightscape Pants", "icon": "inv_pants_06", "prof": "leatherworking", "skill": 235, "out": 1, "sec": 10, "vendor": 16653, "demand": "high", "note": "14 Couros Grossos -> vende direto no NPC por ~1g 66s se o Couro Grosso estiver barato na AH!", "reagents": [(4304, "Thick Leather", 14), (4291, "Silken Thread", 4)]},
    {"spellId": 10556, "itemId": 8197, "nameEn": "Nightscape Boots", "icon": "inv_boots_05", "prof": "leatherworking", "skill": 235, "out": 1, "sec": 10, "vendor": 15800, "demand": "medium", "note": "Botas furtivas (+Furtividade para Ladinos/Druidas) — alta procura na AH!", "reagents": [(4304, "Thick Leather", 16), (8343, "Heavy Silken Thread", 2)]},
    {"spellId": 19052, "itemId": 15086, "nameEn": "Wicked Leather Headband", "icon": "inv_misc_bandana_03", "prof": "leatherworking", "skill": 260, "out": 1, "sec": 9, "vendor": 16900, "demand": "high", "note": "Shuffle clássico de fim de progressão: 12 Couros Rústicos -> vende no NPC ou desencanta em Pó Ilusório!", "reagents": [(8170, "Rugged Leather", 12), (2325, "Black Dye", 1), (14341, "Rune Thread", 1)]},
    {"spellId": 19047, "itemId": 15407, "nameEn": "Cured Rugged Hide", "icon": "inv_misc_pelt_bear_03", "prof": "leatherworking", "skill": 250, "out": 1, "sec": 6, "cdHours": 72, "vendor": 1000, "demand": "high", "note": "Usa cooldown do Saleiro (72h) para curar Pelego Rústico -> ótimo lucro passivo na Couraria 250+!", "reagents": [(8171, "Rugged Hide", 1)]},
    {"spellId": 19058, "itemId": 15564, "nameEn": "Rugged Armor Kit", "icon": "inv_misc_armorkit_09", "prof": "leatherworking", "skill": 250, "out": 1, "sec": 5, "vendor": 1000, "demand": "high", "note": "5 Couros Rústicos -> Kit de Armadura Rústica (+40 Armadura), venda constante na AH.", "reagents": [(8170, "Rugged Leather", 5)]},
    {"spellId": 19093, "itemId": 15088, "nameEn": "Wicked Leather Belt", "icon": "inv_belt_03", "prof": "leatherworking", "skill": 280, "out": 1, "sec": 10, "vendor": 18200, "demand": "medium", "note": "Peça Rústica nv 53 para venda NPC (~1g 82s) ou desencantamento em Pó Ilusório.", "reagents": [(8170, "Rugged Leather", 12), (2325, "Black Dye", 1), (14341, "Rune Thread", 1)]},
    {"spellId": 19084, "itemId": 15063, "nameEn": "Devilsaur Gauntlets", "icon": "inv_gauntlets_26", "prof": "leatherworking", "skill": 290, "out": 1, "sec": 15, "vendor": 21500, "demand": "high", "note": "Luvas BiS pré-raid de Ladinos/Guerreiros/Caçadores! Principal fonte de ouro pesado da Couraria Tribal.", "reagents": [(8170, "Rugged Leather", 30), (15417, "Devilsaur Leather", 8), (14341, "Rune Thread", 1)]},
    {"spellId": 19097, "itemId": 15062, "nameEn": "Devilsaur Leggings", "icon": "inv_pants_wolf", "prof": "leatherworking", "skill": 300, "out": 1, "sec": 15, "vendor": 31000, "demand": "high", "note": "Perneiras BiS pré-raid de físico! Altíssima margem de lucro sobre o Couro de Demossauro.", "reagents": [(8170, "Rugged Leather", 30), (15417, "Devilsaur Leather", 14), (15407, "Cured Rugged Hide", 1), (14341, "Rune Thread", 1)]},

    # --- ALCHEMY (171) ---
    {"spellId": 2330, "itemId": 118, "nameEn": "Minor Healing Potion", "icon": "inv_potion_49", "prof": "alchemy", "skill": 1, "out": 1, "sec": 3, "vendor": 5, "demand": "medium", "note": "1 Botão-da-paz + 1 Folha-prata + Frasco Vazio.", "reagents": [(2447, "Peacebloom", 1), (765, "Silverleaf", 1), (3371, "Empty Vial", 1)]},
    {"spellId": 2331, "itemId": 2455, "nameEn": "Minor Mana Potion", "icon": "inv_potion_70", "prof": "alchemy", "skill": 25, "out": 1, "sec": 3, "vendor": 10, "demand": "medium", "note": "1 Mageroyal + 1 Folha-prata + Frasco Vazio.", "reagents": [(785, "Mageroyal", 1), (765, "Silverleaf", 1), (3371, "Empty Vial", 1)]},
    {"spellId": 2335, "itemId": 2459, "nameEn": "Swiftness Potion", "icon": "inv_potion_95", "prof": "alchemy", "skill": 60, "out": 1, "sec": 3, "vendor": 25, "demand": "high", "note": "Poção de Rapidez (+50% velocidade) — vende o jogo inteiro, inclusive para nível 60 em PvP/raids!", "reagents": [(2452, "Swiftthistle", 1), (2450, "Briarthorn", 1), (3371, "Empty Vial", 1)]},
    {"spellId": 7836, "itemId": 6370, "nameEn": "Blackmouth Oil", "icon": "inv_drink_12", "prof": "alchemy", "skill": 80, "out": 1, "sec": 3, "vendor": 15, "demand": "high", "note": "2 Bocas-negras Oleosos -> Óleo de Boca-negra (base da Poção de Ação Livre!).", "reagents": [(6358, "Oily Blackmouth", 2), (3371, "Empty Vial", 1)]},
    {"spellId": 3447, "itemId": 929, "nameEn": "Healing Potion", "icon": "inv_potion_51", "prof": "alchemy", "skill": 110, "out": 1, "sec": 3, "vendor": 75, "demand": "medium", "note": "Erva-contusa + Espinho-de-briar -> Poção de Cura para personagens nv 12-25.", "reagents": [(2453, "Bruiseweed", 1), (2450, "Briarthorn", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 7837, "itemId": 6371, "nameEn": "Fire Oil", "icon": "inv_potion_38", "prof": "alchemy", "skill": 130, "out": 1, "sec": 3, "vendor": 25, "demand": "high", "note": "2 Pinafogos -> Óleo de Fogo (usado em Elixir de Poder de Fogo e Botas Foguete!).", "reagents": [(6359, "Firefin Snapper", 2), (3371, "Empty Vial", 1)]},
    {"spellId": 6624, "itemId": 5634, "nameEn": "Free Action Potion", "icon": "inv_potion_04", "prof": "alchemy", "skill": 150, "out": 1, "sec": 4, "vendor": 150, "demand": "high", "note": "Imunidade a stun/root por 30s — um dos itens de nível baixo mais lucrativos de toda a Alquimia!", "reagents": [(6358, "Oily Blackmouth", 4), (3820, "Stranglekelp", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 7257, "itemId": 6048, "nameEn": "Shadow Protection Potion", "icon": "inv_potion_44", "prof": "alchemy", "skill": 135, "out": 1, "sec": 4, "vendor": 125, "demand": "high", "note": "1 Musgo-de-sepultura + 1 Sangue-real -> altíssima procura em PvP e Raids.", "reagents": [(3369, "Grave Moss", 1), (3356, "Kingsblood", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 3450, "itemId": 3389, "nameEn": "Elixir of Defense", "icon": "inv_potion_64", "prof": "alchemy", "skill": 130, "out": 1, "sec": 3, "vendor": 100, "demand": "medium", "note": "1 Aço-flor Silvestre + 1 Estrangulalga.", "reagents": [(3355, "Wild Steelbloom", 1), (3820, "Stranglekelp", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 7179, "itemId": 1710, "nameEn": "Greater Healing Potion", "icon": "inv_potion_52", "prof": "alchemy", "skill": 155, "out": 1, "sec": 4, "vendor": 125, "demand": "medium", "note": "1 Raiz-da-vida + 1 Sangue-real.", "reagents": [(3357, "Liferoot", 1), (3356, "Kingsblood", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 11448, "itemId": 3827, "nameEn": "Mana Potion", "icon": "inv_potion_72", "prof": "alchemy", "skill": 160, "out": 1, "sec": 4, "vendor": 120, "demand": "medium", "note": "1 Estrangulalga + 1 Sangue-real.", "reagents": [(3820, "Stranglekelp", 1), (3356, "Kingsblood", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 11453, "itemId": 3823, "nameEn": "Lesser Invisibility Potion", "icon": "inv_potion_18", "prof": "alchemy", "skill": 165, "out": 1, "sec": 4, "vendor": 150, "demand": "high", "note": "1 Folha-pálida + 1 Aço-flor Silvestre — vende rápido para masmorras e skips.", "reagents": [(3818, "Fadeleaf", 1), (3355, "Wild Steelbloom", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 7258, "itemId": 6049, "nameEn": "Fire Protection Potion", "icon": "inv_potion_16", "prof": "alchemy", "skill": 165, "out": 1, "sec": 4, "vendor": 150, "demand": "high", "note": "1 Bolsa de Chamas Pequena + 1 Óleo de Fogo — grande saída para PvP e Raids!", "reagents": [(4402, "Small Flame Sac", 1), (6359, "Firefin Snapper", 2), (3372, "Leaded Vial", 1)]},
    {"spellId": 3452, "itemId": 3825, "nameEn": "Elixir of Lesser Fortitude", "icon": "inv_potion_43", "prof": "alchemy", "skill": 175, "out": 1, "sec": 4, "vendor": 150, "demand": "high", "note": "1 Aço-flor Silvestre + 1 Espinho-dourado (+Vida máxima para tanks e leveling).", "reagents": [(3355, "Wild Steelbloom", 1), (3821, "Goldthorn", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 7259, "itemId": 6050, "nameEn": "Frost Protection Potion", "icon": "inv_potion_13", "prof": "alchemy", "skill": 190, "out": 1, "sec": 4, "vendor": 200, "demand": "high", "note": "1 Invernalia + 1 Espinho-dourado — procurada contra Magos em PvP e chefes de gelo.", "reagents": [(3819, "Wintersbite", 1), (3821, "Goldthorn", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 7256, "itemId": 6052, "nameEn": "Nature Protection Potion", "icon": "inv_potion_06", "prof": "alchemy", "skill": 190, "out": 1, "sec": 4, "vendor": 200, "demand": "high", "note": "1 Raiz-da-vida + 1 Estrangulalga -> venda altíssima para Maraudon, Zul'Gurub e Ahn'Qiraj!", "reagents": [(3357, "Liferoot", 1), (3820, "Stranglekelp", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 3454, "itemId": 3829, "nameEn": "Frost Oil", "icon": "inv_potion_20", "prof": "alchemy", "skill": 200, "out": 1, "sec": 4, "vendor": 250, "demand": "high", "note": "4 Bigodes-de-khadgar + 2 Invernadias -> exigido em missões dos Ermos/Alterac, ótima margem!", "reagents": [(3358, "Khadgar's Whisker", 4), (3819, "Wintersbite", 2), (3372, "Leaded Vial", 1)]},
    {"spellId": 11461, "itemId": 6149, "nameEn": "Greater Mana Potion", "icon": "inv_potion_73", "prof": "alchemy", "skill": 205, "out": 1, "sec": 4, "vendor": 200, "demand": "high", "note": "1 Bigode-de-khadgar + 1 Espinho-dourado.", "reagents": [(3358, "Khadgar's Whisker", 1), (3821, "Goldthorn", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 11464, "itemId": 8956, "nameEn": "Oil of Immolation", "icon": "inv_potion_11", "prof": "alchemy", "skill": 205, "out": 1, "sec": 4, "vendor": 200, "demand": "high", "note": "1 Ignídea + 1 Espinho-dourado -> dano de fogo em área constante (favorito de Paladinos/Tanks AoE!).", "reagents": [(4625, "Firebloom", 1), (3821, "Goldthorn", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 11460, "itemId": 9030, "nameEn": "Restorative Potion", "icon": "inv_potion_01", "prof": "alchemy", "skill": 210, "out": 1, "sec": 4, "vendor": 250, "demand": "high", "note": "1 Terra Elemental + 1 Espinho-dourado -> remove maldições/venenos/magia a cada 5s!", "reagents": [(7067, "Elemental Earth", 1), (3821, "Goldthorn", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 11457, "itemId": 3928, "nameEn": "Superior Healing Potion", "icon": "inv_potion_53", "prof": "alchemy", "skill": 215, "out": 1, "sec": 4, "vendor": 250, "demand": "high", "note": "1 Erva-do-sol + 1 Bigode-de-khadgar — poção de cura de alto giro do nv 35 ao 52!", "reagents": [(8838, "Sungrass", 1), (3358, "Khadgar's Whisker", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 11468, "itemId": 9155, "nameEn": "Arcane Elixir", "icon": "inv_potion_30", "prof": "alchemy", "skill": 235, "out": 1, "sec": 4, "vendor": 300, "demand": "high", "note": "1 Erva-cega + 1 Espinho-dourado -> +20 Dano Mágico para todos os casters!", "reagents": [(8839, "Blindweed", 1), (3821, "Goldthorn", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 11472, "itemId": 9172, "nameEn": "Invisibility Potion", "icon": "inv_potion_25", "prof": "alchemy", "skill": 235, "out": 1, "sec": 4, "vendor": 350, "demand": "high", "note": "1 Cogumelo-fantasma + 1 Erva-do-sol — altíssima demanda!", "reagents": [(8845, "Ghost Mushroom", 1), (8838, "Sungrass", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 11479, "itemId": 9187, "nameEn": "Elixir of Greater Agility", "icon": "inv_potion_94", "prof": "alchemy", "skill": 240, "out": 1, "sec": 4, "vendor": 250, "demand": "high", "note": "1 Erva-do-sol + 1 Espinho-dourado (+25 Agilidade).", "reagents": [(8838, "Sungrass", 1), (3821, "Goldthorn", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 11476, "itemId": 9088, "nameEn": "Gift of Arthas", "icon": "inv_potion_28", "prof": "alchemy", "skill": 240, "out": 1, "sec": 4, "vendor": 250, "demand": "high", "note": "1 Lágrimas-de-arthas + 1 Erva-cega -> debuff de dano físico extra em chefes de raid!", "reagents": [(8836, "Arthas' Tears", 1), (8839, "Blindweed", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 11480, "itemId": 9206, "nameEn": "Elixir of Greater Strength", "icon": "inv_potion_61", "prof": "alchemy", "skill": 245, "out": 1, "sec": 4, "vendor": 300, "demand": "high", "note": "1 Erva-do-sol + 1 Sangue-de-grom (+25 Força).", "reagents": [(8838, "Sungrass", 1), (8846, "Gromsblood", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 25146, "itemId": 7068, "nameEn": "Elemental Fire", "icon": "spell_fire_fire", "prof": "alchemy", "skill": 250, "out": 3, "sec": 10, "vendor": 400, "demand": "high", "note": "Transmutação de Fogo Elemental (apenas 10 min de recarga!): 1 Coração de Fogo vira 3 Fogos Elementais!", "reagents": [(7077, "Heart of Fire", 1)]},
    {"spellId": 11478, "itemId": 9264, "nameEn": "Elixir of Shadow Power", "icon": "inv_potion_46", "prof": "alchemy", "skill": 250, "out": 1, "sec": 4, "vendor": 350, "demand": "high", "note": "3 Cogumelos-fantasma -> +40 Dano de Sombra (obrigatório para Bruxos e Sacerdotes Sombra!).", "reagents": [(8845, "Ghost Mushroom", 3), (8925, "Crystal Vial", 1)]},
    {"spellId": 11477, "itemId": 9224, "nameEn": "Potion of Demon Slaying", "icon": "inv_potion_27", "prof": "alchemy", "skill": 250, "out": 1, "sec": 4, "vendor": 350, "demand": "high", "note": "1 Sangue-de-grom + 1 Cogumelo-fantasma -> +265 Poder de Ataque contra demônios!", "reagents": [(8846, "Gromsblood", 1), (8845, "Ghost Mushroom", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 3453, "itemId": 3387, "nameEn": "Limited Invulnerability Potion", "icon": "inv_potion_62", "prof": "alchemy", "skill": 250, "out": 1, "sec": 4, "vendor": 350, "demand": "high", "note": "2 Ervas-cegas + 1 Cogumelo-fantasma -> Imunidade física por 6s (LIP), um dos maiores lucros de toda a Alquimia!", "reagents": [(8839, "Blindweed", 2), (8845, "Ghost Mushroom", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 17553, "itemId": 13443, "nameEn": "Superior Mana Potion", "icon": "inv_potion_74", "prof": "alchemy", "skill": 260, "out": 1, "sec": 4, "vendor": 350, "demand": "high", "note": "2 Ervas-do-sol + 2 Ervas-cegas -> excelente saída e custo-benefício!", "reagents": [(8838, "Sungrass", 2), (8839, "Blindweed", 2), (8925, "Crystal Vial", 1)]},
    {"spellId": 17551, "itemId": 13423, "nameEn": "Stonescale Oil", "icon": "inv_potion_68", "prof": "alchemy", "skill": 250, "out": 1, "sec": 3, "vendor": 50, "demand": "high", "note": "1 Enguia Escama-pétrea + Frasco Chumbado -> Óleo de Escama-pétrea.", "reagents": [(13422, "Stonescale Eel", 1), (3372, "Leaded Vial", 1)]},
    {"spellId": 17556, "itemId": 13446, "nameEn": "Major Healing Potion", "icon": "inv_potion_54", "prof": "alchemy", "skill": 275, "out": 1, "sec": 4, "vendor": 500, "demand": "high", "note": "2 Sansãs-dourados + 1 Prata-da-montanha -> consumível padrão de raid/PvP!", "reagents": [(13464, "Golden Sansam", 2), (13465, "Mountain Silversage", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 17573, "itemId": 13452, "nameEn": "Elixir of the Mongoose", "icon": "inv_potion_32", "prof": "alchemy", "skill": 280, "out": 1, "sec": 5, "vendor": 500, "demand": "high", "note": "2 Pratas-da-montanha + 2 Pragas-florescentes -> consumível mais vendido de DPS físico no nível 60!", "reagents": [(13465, "Mountain Silversage", 2), (13466, "Plaguebloom", 2), (8925, "Crystal Vial", 1)]},
    {"spellId": 17574, "itemId": 13457, "nameEn": "Greater Fire Protection Potion", "icon": "inv_potion_24", "prof": "alchemy", "skill": 290, "out": 1, "sec": 5, "vendor": 500, "demand": "high", "note": "1 Fogo Elemental + 1 Folha-de-sonho -> venda absurda toda noite de Núcleo Derretido / Covil Asa Negra!", "reagents": [(7068, "Elemental Fire", 1), (13463, "Dreamfoil", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 17580, "itemId": 13444, "nameEn": "Major Mana Potion", "icon": "inv_potion_76", "prof": "alchemy", "skill": 295, "out": 1, "sec": 5, "vendor": 500, "demand": "high", "note": "3 Folhas-de-sonho + 2 Chapéus-de-gelo -> consumível obrigatório de Healers e Casters.", "reagents": [(13463, "Dreamfoil", 3), (13467, "Icecap", 2), (8925, "Crystal Vial", 1)]},
    {"spellId": 17187, "itemId": 12360, "nameEn": "Arcanite Bar", "icon": "inv_misc_stonetablet_05", "prof": "alchemy", "skill": 275, "out": 1, "sec": 10, "cdHours": 48, "vendor": 5000, "demand": "high", "note": "Transmutação (48h de recarga): 1 Cristal Arcano + 1 Barra de Tório -> ouro passivo garantido!", "reagents": [(12363, "Arcane Crystal", 1), (10620, "Thorium Ore", 1)]},
    {"spellId": 17635, "itemId": 13511, "nameEn": "Flask of Distilled Wisdom", "icon": "inv_potion_97", "prof": "alchemy", "skill": 300, "out": 1, "sec": 10, "vendor": 10000, "demand": "high", "note": "30 Folhas-de-sonho + 10 Chapéus-de-gelo + 1 Lótus Preto.", "reagents": [(13463, "Dreamfoil", 30), (13467, "Icecap", 10), (13468, "Black Lotus", 1), (8925, "Crystal Vial", 1)]},
    {"spellId": 17636, "itemId": 13510, "nameEn": "Flask of the Titans", "icon": "inv_potion_62", "prof": "alchemy", "skill": 300, "out": 1, "sec": 10, "vendor": 10000, "demand": "high", "note": "30 Sangues-de-grom + 10 Enguias Escama-pétrea + 1 Lótus Preto.", "reagents": [(8846, "Gromsblood", 30), (13422, "Stonescale Eel", 10), (13468, "Black Lotus", 1), (8925, "Crystal Vial", 1)]},

    # --- TAILORING (197) ---
    {"spellId": 2963, "itemId": 2996, "nameEn": "Bolt of Linen Cloth", "icon": "inv_fabric_linen_02", "prof": "tailoring", "skill": 1, "out": 1, "sec": 3, "vendor": 40, "demand": "high", "note": "2 Panos de Linho -> 1 Peça de Linho.", "reagents": [(2589, "Linen Cloth", 2)]},
    {"spellId": 3755, "itemId": 4238, "nameEn": "Linen Bag", "icon": "inv_misc_bag_01", "prof": "tailoring", "skill": 45, "out": 1, "sec": 5, "vendor": 200, "demand": "high", "note": "Bolsa de 6 espaços feita com 6 Pano de Linho — giro constante para personagens novos.", "reagents": [(2589, "Linen Cloth", 6), (2320, "Coarse Thread", 3)]},
    {"spellId": 2964, "itemId": 2997, "nameEn": "Bolt of Woolen Cloth", "icon": "inv_fabric_wool_03", "prof": "tailoring", "skill": 75, "out": 1, "sec": 3, "vendor": 100, "demand": "high", "note": "3 Panos de Lã -> 1 Peça de Lã.", "reagents": [(2592, "Wool Cloth", 3)]},
    {"spellId": 3757, "itemId": 4240, "nameEn": "Woolen Bag", "icon": "inv_misc_bag_10", "prof": "tailoring", "skill": 80, "out": 1, "sec": 6, "vendor": 500, "demand": "high", "note": "Bolsa de 8 espaços (9 Panos de Lã) — ótima conversão de Pano de Lã.", "reagents": [(2592, "Wool Cloth", 9), (2321, "Fine Thread", 1)]},
    {"spellId": 3839, "itemId": 4305, "nameEn": "Bolt of Silk Cloth", "icon": "inv_fabric_silk_03", "prof": "tailoring", "skill": 125, "out": 1, "sec": 4, "vendor": 600, "demand": "high", "note": "4 Panos de Seda -> 1 Peça de Seda.", "reagents": [(4306, "Silk Cloth", 4)]},
    {"spellId": 8762, "itemId": 7048, "nameEn": "Azure Silk Hood", "icon": "inv_helmet_29", "prof": "tailoring", "skill": 145, "out": 1, "sec": 6, "vendor": 2100, "demand": "medium", "note": "Capuz de Seda (+Dano de Gelo) barato de fabricar.", "reagents": [(4306, "Silk Cloth", 8), (6260, "Blue Dye", 2), (2321, "Fine Thread", 1)]},
    {"spellId": 3813, "itemId": 4245, "nameEn": "Small Silk Pack", "icon": "inv_misc_bag_07", "prof": "tailoring", "skill": 150, "out": 1, "sec": 8, "vendor": 3000, "demand": "high", "note": "Bolsa de 10 espaços (12 Panos de Seda + 3 Couros Pesados).", "reagents": [(4306, "Silk Cloth", 12), (4234, "Heavy Leather", 3), (2321, "Fine Thread", 2)]},
    {"spellId": 3865, "itemId": 4339, "nameEn": "Bolt of Mageweave", "icon": "inv_fabric_mageweave_03", "prof": "tailoring", "skill": 175, "out": 1, "sec": 4, "vendor": 1000, "demand": "high", "note": "5 Panos de Tecido Mágico -> 1 Peça de Tecido Mágico.", "reagents": [(4338, "Mageweave Cloth", 5)]},
    {"spellId": 8782, "itemId": 7058, "nameEn": "Crimson Silk Vest", "icon": "inv_shirt_red_01", "prof": "tailoring", "skill": 185, "out": 1, "sec": 7, "vendor": 5000, "demand": "medium", "note": "16 Panos de Seda -> vende bem no NPC (~50s) ou desencanta em Pó da Visão!", "reagents": [(4306, "Silk Cloth", 16), (2604, "Red Dye", 2), (2321, "Fine Thread", 2)]},
    {"spellId": 8786, "itemId": 7062, "nameEn": "Crimson Silk Pantaloons", "icon": "inv_pants_06", "prof": "tailoring", "skill": 195, "out": 1, "sec": 7, "vendor": 6100, "demand": "medium", "note": "Calças de Seda Carmesim (+Intelecto) ou desencantamento lucrativo.", "reagents": [(4306, "Silk Cloth", 16), (2604, "Red Dye", 2), (4291, "Silken Thread", 2)]},
    {"spellId": 12045, "itemId": 9999, "nameEn": "Black Mageweave Leggings", "icon": "inv_pants_09", "prof": "tailoring", "skill": 205, "out": 1, "sec": 7, "vendor": 7200, "demand": "high", "note": "10 Panos de Tecido Mágico -> perneiras +Intelecto/+Espírito super populares no nv 36!", "reagents": [(4338, "Mageweave Cloth", 10), (4291, "Silken Thread", 2)]},
    {"spellId": 12049, "itemId": 10008, "nameEn": "White Bandit Mask", "icon": "inv_misc_cape_11", "prof": "tailoring", "skill": 215, "out": 1, "sec": 6, "vendor": 6087, "demand": "high", "note": "O maior shuffle de Tecido Mágico do WoW: só 5 Panos (1 Peça) -> desencanta em Pó da Visão/Essência Astral ou vende no NPC (~60s)!", "reagents": [(4338, "Mageweave Cloth", 5), (2324, "Bleach", 1), (8343, "Heavy Silken Thread", 1)]},
    {"spellId": 12065, "itemId": 10050, "nameEn": "Mageweave Bag", "icon": "inv_misc_bag_10_black", "prof": "tailoring", "skill": 225, "out": 1, "sec": 10, "vendor": 5000, "demand": "high", "note": "Bolsa de 12 espaços (20 Panos de Tecido Mágico + 2 Fios de Seda) — sempre vende rápido!", "reagents": [(4338, "Mageweave Cloth", 20), (4291, "Silken Thread", 2)]},
    {"spellId": 12059, "itemId": 10025, "nameEn": "Shadoweave Mask", "icon": "inv_helmet_27", "prof": "tailoring", "skill": 225, "out": 1, "sec": 8, "vendor": 9400, "demand": "medium", "note": "Exigida na missão de Alfaiataria em Garganta Abrasadora + ótima para Sacerdotes/Bruxos (+24 Dano de Sombra)!", "reagents": [(4338, "Mageweave Cloth", 10), (10285, "Shadow Silk", 8), (8343, "Heavy Silken Thread", 2)]},
    {"spellId": 12052, "itemId": 10019, "nameEn": "Dreamweave Gloves", "icon": "inv_gauntlets_18", "prof": "tailoring", "skill": 225, "out": 1, "sec": 9, "vendor": 8800, "demand": "medium", "note": "Luvas azuis nv 40 (+18 Dano Mágico!) usando Vinhaselvagem + Coração da Selva.", "reagents": [(4338, "Mageweave Cloth", 20), (8153, "Wildvine", 4), (10286, "Heart of the Wild", 2), (8343, "Heavy Silken Thread", 2)]},
    {"spellId": 12055, "itemId": 10021, "nameEn": "Dreamweave Vest", "icon": "inv_chest_cloth_25", "prof": "tailoring", "skill": 225, "out": 1, "sec": 10, "vendor": 12500, "demand": "medium", "note": "Colete azul nv 40 (+18 Dano Mágico + Intelecto/Espírito) — vende excelente para casters!", "reagents": [(4338, "Mageweave Cloth", 30), (8153, "Wildvine", 6), (10286, "Heart of the Wild", 2), (8343, "Heavy Silken Thread", 2)]},
    {"spellId": 12077, "itemId": 10024, "nameEn": "Black Mageweave Headband", "icon": "inv_misc_bandana_03", "prof": "tailoring", "skill": 230, "out": 1, "sec": 8, "vendor": 10190, "demand": "medium", "note": "15 Panos de Tecido Mágico -> item verde nv 41 ótimo para desencantar em Pó dos Sonhos ou vender no NPC (~1g 01s)!", "reagents": [(4338, "Mageweave Cloth", 15), (8343, "Heavy Silken Thread", 2)]},
    {"spellId": 12079, "itemId": 10051, "nameEn": "Red Mageweave Bag", "icon": "inv_misc_bag_10_red", "prof": "tailoring", "skill": 235, "out": 1, "sec": 10, "vendor": 5000, "demand": "high", "note": "Bolsa vermelha de 12 espaços — giro constante na AH.", "reagents": [(4338, "Mageweave Cloth", 20), (2604, "Red Dye", 2), (8343, "Heavy Silken Thread", 2)]},
    {"spellId": 12085, "itemId": 10041, "nameEn": "Dreamweave Circlet", "icon": "inv_crown_01", "prof": "tailoring", "skill": 240, "out": 1, "sec": 10, "vendor": 14800, "demand": "medium", "note": "Tiara azul nv 45 (+21 Dano Mágico/Cura) — excelente margem de criação!", "reagents": [(4338, "Mageweave Cloth", 15), (8153, "Wildvine", 4), (7911, "Truesilver Ore", 1), (8343, "Heavy Silken Thread", 2)]},
    {"spellId": 18402, "itemId": 14042, "nameEn": "Cindercloth Vest", "icon": "inv_chest_cloth_07", "prof": "tailoring", "skill": 245, "out": 1, "sec": 9, "vendor": 14500, "demand": "medium", "note": "+Dano de Fogo para Magos e Bruxos nv 47+ usando Coração de Fogo.", "reagents": [(4338, "Mageweave Cloth", 25), (7077, "Heart of Fire", 1), (14341, "Rune Thread", 1)]},
    {"spellId": 18401, "itemId": 14048, "nameEn": "Bolt of Runecloth", "icon": "inv_fabric_purplefire_02", "prof": "tailoring", "skill": 250, "out": 1, "sec": 4, "vendor": 1600, "demand": "high", "note": "5 Panos Rúnicos -> 1 Peça de Pano Rúnico.", "reagents": [(14047, "Runecloth", 5)]},
    {"spellId": 18405, "itemId": 14046, "nameEn": "Runecloth Bag", "icon": "inv_misc_bag_19", "prof": "tailoring", "skill": 260, "out": 1, "sec": 12, "vendor": 10000, "demand": "high", "note": "Bolsa de 14 espaços (25 Panos Rúnicos + 2 Couros Rústicos) — um dos itens mais vendidos de todo servidor!", "reagents": [(14047, "Runecloth", 25), (8170, "Rugged Leather", 2), (14341, "Rune Thread", 1)]},
    {"spellId": 18560, "itemId": 14342, "nameEn": "Mooncloth", "icon": "inv_fabric_moonrag_01", "prof": "tailoring", "skill": 250, "out": 1, "sec": 10, "cdHours": 96, "vendor": 2000, "demand": "high", "note": "2 Tecidos Vis no Poço Lunar (recarga de 96h) -> Tecido Lunar (lucro passivo excelente!).", "reagents": [(14256, "Felcloth", 2)]},

    # --- BLACKSMITHING (164) ---
    {"spellId": 2660, "itemId": 2862, "nameEn": "Rough Sharpening Stone", "icon": "inv_stone_sharpeningstone_01", "prof": "blacksmithing", "skill": 1, "out": 1, "sec": 3, "vendor": 4, "demand": "medium", "note": "1 Pedra Bruta -> Pedra de Afiar Bruta (+2 Dano de Arma).", "reagents": [(2835, "Rough Stone", 1)]},
    {"spellId": 2665, "itemId": 2863, "nameEn": "Coarse Sharpening Stone", "icon": "inv_stone_sharpeningstone_02", "prof": "blacksmithing", "skill": 65, "out": 1, "sec": 3, "vendor": 15, "demand": "medium", "note": "1 Pedra Grossa -> Pedra de Afiar Grossa (+3 Dano).", "reagents": [(2836, "Coarse Stone", 1)]},
    {"spellId": 2674, "itemId": 2871, "nameEn": "Heavy Sharpening Stone", "icon": "inv_stone_sharpeningstone_03", "prof": "blacksmithing", "skill": 125, "out": 1, "sec": 4, "vendor": 60, "demand": "medium", "note": "1 Pedra Pesada -> Pedra de Afiar Pesada (+4 Dano).", "reagents": [(2838, "Heavy Stone", 1)]},
    {"spellId": 3337, "itemId": 3486, "nameEn": "Heavy Grinding Stone", "icon": "inv_stone_grindingstone_03", "prof": "blacksmithing", "skill": 125, "out": 1, "sec": 4, "vendor": 100, "demand": "high", "note": "3 Pedras Pesadas -> Pedra de Amolar Pesada (usada em dezenas de armas/armaduras nv 28-40!).", "reagents": [(2838, "Heavy Stone", 3)]},
    {"spellId": 14379, "itemId": 11128, "nameEn": "Golden Rod", "icon": "inv_staff_10", "prof": "blacksmithing", "skill": 150, "out": 1, "sec": 6, "vendor": 400, "demand": "high", "note": "Bastão Dourado obrigatório para TODOS os Encantadores no skill 150 — margem altíssima na AH!", "reagents": [(2776, "Gold Ore", 1), (2836, "Coarse Stone", 4)]},
    {"spellId": 19666, "itemId": 15869, "nameEn": "Silver Skeleton Key", "icon": "inv_misc_key_03", "prof": "blacksmithing", "skill": 150, "out": 2, "sec": 5, "vendor": 150, "demand": "medium", "note": "Abre baús trancados até perícia 100 (produz 2 chaves).", "reagents": [(2775, "Silver Ore", 1), (2838, "Heavy Stone", 1)]},
    {"spellId": 7223, "itemId": 6041, "nameEn": "Steel Weapon Chain", "icon": "inv_misc_armorkit_10", "prof": "blacksmithing", "skill": 190, "out": 1, "sec": 8, "vendor": 1200, "demand": "high", "note": "Corrente de Aço (Imune a Desarmar!) — muito comprada para armas de PvP!", "reagents": [(2772, "Iron Ore", 8), (3857, "Coal", 8), (2838, "Heavy Stone", 6), (4234, "Heavy Leather", 4)]},
    {"spellId": 19667, "itemId": 15870, "nameEn": "Golden Skeleton Key", "icon": "inv_misc_key_11", "prof": "blacksmithing", "skill": 200, "out": 2, "sec": 5, "vendor": 350, "demand": "medium", "note": "Abre baús e portas trancadas até perícia 175 (produz 2 chaves).", "reagents": [(2776, "Gold Ore", 1), (2838, "Heavy Stone", 1)]},
    {"spellId": 9920, "itemId": 7964, "nameEn": "Solid Sharpening Stone", "icon": "inv_stone_sharpeningstone_04", "prof": "blacksmithing", "skill": 200, "out": 1, "sec": 4, "vendor": 100, "demand": "high", "note": "1 Pedra Maciça -> Pedra de Afiar Maciça (+6 Dano).", "reagents": [(7912, "Solid Stone", 1)]},
    {"spellId": 9926, "itemId": 7965, "nameEn": "Solid Weightstone", "icon": "inv_stone_weightstone_04", "prof": "blacksmithing", "skill": 200, "out": 1, "sec": 4, "vendor": 100, "demand": "medium", "note": "1 Pedra Maciça + 1 Pano de Seda -> +6 Dano em maças/cajados.", "reagents": [(7912, "Solid Stone", 1), (4306, "Silk Cloth", 1)]},
    {"spellId": 9928, "itemId": 7966, "nameEn": "Solid Grinding Stone", "icon": "inv_stone_grindingstone_04", "prof": "blacksmithing", "skill": 200, "out": 1, "sec": 4, "vendor": 200, "demand": "high", "note": "4 Pedras Maciças -> Pedra de Amolar Maciça.", "reagents": [(7912, "Solid Stone", 4)]},
    {"spellId": 14380, "itemId": 11144, "nameEn": "Truesilver Rod", "icon": "inv_staff_11", "prof": "blacksmithing", "skill": 200, "out": 1, "sec": 6, "vendor": 600, "demand": "high", "note": "Bastão de Veraprata obrigatório para TODOS os Encantadores no skill 200 — lucro excelente comprando na AH!", "reagents": [(7911, "Truesilver Ore", 1), (2838, "Heavy Stone", 3)]},
    {"spellId": 9974, "itemId": 7969, "nameEn": "Mithril Spurs", "icon": "inv_misc_armorkit_03", "prof": "blacksmithing", "skill": 215, "out": 1, "sec": 8, "vendor": 500, "demand": "high", "note": "4 Barras de Mithril + 3 Pedras Maciças -> Esporas de Mithril (+Velocidade de Montaria)!", "reagents": [(3858, "Mithril Ore", 4), (7912, "Solid Stone", 3)]},
    {"spellId": 9939, "itemId": 7967, "nameEn": "Mithril Shield Spike", "icon": "inv_ingot_08", "prof": "blacksmithing", "skill": 215, "out": 1, "sec": 8, "vendor": 1500, "demand": "high", "note": "Espigão de Escudo de Mithril (reflete dano ao bloquear — favorito de Guerreiros e Paladinos AoE!).", "reagents": [(3858, "Mithril Ore", 4), (7911, "Truesilver Ore", 2), (7912, "Solid Stone", 4)]},
    {"spellId": 9966, "itemId": 7930, "nameEn": "Heavy Mithril Breastplate", "icon": "inv_chest_plate04", "prof": "blacksmithing", "skill": 230, "out": 1, "sec": 10, "vendor": 16500, "demand": "medium", "note": "Peitoral de Placas nv 41 — procurado para ordem de Mithril e guerreiros/paladinos recém-40!", "reagents": [(3858, "Mithril Ore", 16)]},
    {"spellId": 9970, "itemId": 7931, "nameEn": "Mithril Coif", "icon": "inv_helmet_35", "prof": "blacksmithing", "skill": 230, "out": 1, "sec": 9, "vendor": 13900, "demand": "medium", "note": "Elmo de Mithril nv 41 usado na trilha da Ordem do Mithril e desencantamento.", "reagents": [(3858, "Mithril Ore", 10), (4338, "Mageweave Cloth", 6)]},
    {"spellId": 19668, "itemId": 15871, "nameEn": "Truesilver Skeleton Key", "icon": "inv_misc_key_08", "prof": "blacksmithing", "skill": 245, "out": 2, "sec": 5, "vendor": 500, "demand": "medium", "note": "Abre fechaduras até perícia 225 (produz 2 chaves).", "reagents": [(7911, "Truesilver Ore", 1), (7912, "Solid Stone", 4)]},
    {"spellId": 16641, "itemId": 12404, "nameEn": "Dense Sharpening Stone", "icon": "inv_stone_sharpeningstone_05", "prof": "blacksmithing", "skill": 250, "out": 1, "sec": 4, "vendor": 150, "demand": "high", "note": "1 Pedra Densa -> Pedra de Afiar Densa (+8 Dano de Arma, altíssima saída em Raids!).", "reagents": [(12365, "Dense Stone", 1)]},
    {"spellId": 22757, "itemId": 18262, "nameEn": "Elemental Sharpening Stone", "icon": "inv_stone_02", "prof": "blacksmithing", "skill": 300, "out": 1, "sec": 8, "vendor": 500, "demand": "high", "note": "2 Terras Elementais + 3 Pedras Densas -> +2% Crítico na arma (BiS absoluto de Guerreiros e Ladinos!).", "reagents": [(7067, "Elemental Earth", 2), (12365, "Dense Stone", 3)]},

    # --- ENGINEERING (202) ---
    {"spellId": 3918, "itemId": 4357, "nameEn": "Rough Blasting Powder", "icon": "inv_misc_dust_01", "prof": "engineering", "skill": 1, "out": 1, "sec": 2, "vendor": 4, "demand": "medium", "note": "1 Pedra Bruta -> Pólvora Bruta.", "reagents": [(2835, "Rough Stone", 1)]},
    {"spellId": 3922, "itemId": 4360, "nameEn": "Rough Copper Bomb", "icon": "inv_misc_bomb_09", "prof": "engineering", "skill": 30, "out": 2, "sec": 4, "vendor": 40, "demand": "medium", "note": "Bomba inicial de Cobre com stun em área.", "reagents": [(2770, "Copper Ore", 1), (2835, "Rough Stone", 2), (2589, "Linen Cloth", 1)]},
    {"spellId": 3931, "itemId": 4365, "nameEn": "Coarse Dynamite", "icon": "inv_misc_bomb_06", "prof": "engineering", "skill": 75, "out": 1, "sec": 3, "vendor": 50, "demand": "medium", "note": "3 Pedras Grossas + 1 Pano de Linho.", "reagents": [(2836, "Coarse Stone", 3), (2589, "Linen Cloth", 1)]},
    {"spellId": 3941, "itemId": 4366, "nameEn": "Target Dummy", "icon": "inv_crate_06", "prof": "engineering", "skill": 85, "out": 1, "sec": 6, "vendor": 300, "demand": "high", "note": "Boneco-alvo salva-vidas em leveling/masmorras — boa procura na AH.", "reagents": [(2770, "Copper Ore", 2), (2771, "Tin Ore", 1), (2592, "Wool Cloth", 1), (2319, "Medium Leather", 1)]},
    {"spellId": 3938, "itemId": 4382, "nameEn": "Bronze Framework", "icon": "inv_gizmo_bronze_01", "prof": "engineering", "skill": 100, "out": 1, "sec": 4, "vendor": 600, "demand": "medium", "note": "Componente intermediário usado em Ovelha Explosiva e Bonecos.", "reagents": [(2770, "Copper Ore", 1), (2771, "Tin Ore", 1), (2319, "Medium Leather", 1), (2592, "Wool Cloth", 1)]},
    {"spellId": 3945, "itemId": 4387, "nameEn": "Iron Strut", "icon": "inv_spear_05", "prof": "engineering", "skill": 140, "out": 1, "sec": 4, "vendor": 400, "demand": "medium", "note": "2 Barras de Ferro -> Escora de Ferro usada em diversas peças de Engenharia.", "reagents": [(2772, "Iron Ore", 2)]},
    {"spellId": 3944, "itemId": 4384, "nameEn": "Explosive Sheep", "icon": "spell_nature_polymorph", "prof": "engineering", "skill": 150, "out": 1, "sec": 6, "vendor": 500, "demand": "medium", "note": "Ovelha Explosiva para detectar furtivos e dano em área.", "reagents": [(2770, "Copper Ore", 2), (2771, "Tin Ore", 2), (2592, "Wool Cloth", 2), (2319, "Medium Leather", 1)]},
    {"spellId": 3953, "itemId": 4389, "nameEn": "Gyrochronatom", "icon": "inv_misc_pocketwatch_02", "prof": "engineering", "skill": 170, "out": 1, "sec": 5, "vendor": 750, "demand": "high", "note": "Item pedido em missão nos Ermos (Lotwil Veriatus) — jogadores sem Engenharia pagam caro na AH!", "reagents": [(2772, "Iron Ore", 1), (2776, "Gold Ore", 1)]},
    {"spellId": 3950, "itemId": 4390, "nameEn": "Iron Grenade", "icon": "inv_misc_bomb_08", "prof": "engineering", "skill": 175, "out": 2, "sec": 4, "vendor": 125, "demand": "high", "note": "Granada de Ferro (stun em área barato): consumível clássico de PvP do nv 30 ao 60!", "reagents": [(2772, "Iron Ore", 1), (2838, "Heavy Stone", 1), (4306, "Silk Cloth", 1)]},
    {"spellId": 12584, "itemId": 10505, "nameEn": "Solid Blasting Powder", "icon": "inv_misc_powder_black", "prof": "engineering", "skill": 175, "out": 1, "sec": 2, "vendor": 40, "demand": "high", "note": "2 Pedras Maciças -> Pólvora Maciça (base da Carga de Sapador Goblin e bombas de Mithril!).", "reagents": [(7912, "Solid Stone", 2)]},
    {"spellId": 12585, "itemId": 10507, "nameEn": "Solid Dynamite", "icon": "inv_misc_bomb_06", "prof": "engineering", "skill": 175, "out": 2, "sec": 3, "vendor": 100, "demand": "high", "note": "Dinamite Maciça (qualquer jogador sem Engenharia pode usar para missões/pull AoE!).", "reagents": [(7912, "Solid Stone", 2), (4306, "Silk Cloth", 1)]},
    {"spellId": 12591, "itemId": 10559, "nameEn": "Mithril Tube", "icon": "inv_musket_01", "prof": "engineering", "skill": 195, "out": 1, "sec": 4, "vendor": 400, "demand": "high", "note": "3 Barras de Mithril -> Tubo de Mithril (exigido em missões e miras!).", "reagents": [(3858, "Mithril Ore", 3)]},
    {"spellId": 12594, "itemId": 10560, "nameEn": "Unstable Trigger", "icon": "inv_battery_01", "prof": "engineering", "skill": 200, "out": 1, "sec": 4, "vendor": 350, "demand": "high", "note": "Gatilho Instável (ingrediente direto da Carga de Sapador Goblin e Bomba Altamente Explosiva!).", "reagents": [(3858, "Mithril Ore", 1), (4338, "Mageweave Cloth", 1), (7912, "Solid Stone", 2)]},
    {"spellId": 12619, "itemId": 10646, "nameEn": "Goblin Sapper Charge", "icon": "inv_misc_bomb_07", "prof": "engineering", "skill": 205, "out": 1, "sec": 6, "vendor": 500, "demand": "high", "note": "Carga de Sapador Goblin — um dos consumíveis mais lucrativos da Engenharia em Raids e PvP!", "reagents": [(4338, "Mageweave Cloth", 1), (7912, "Solid Stone", 6), (4625, "Firebloom", 1)]},
    {"spellId": 12599, "itemId": 10514, "nameEn": "Mithril Frag Bomb", "icon": "inv_misc_bomb_02", "prof": "engineering", "skill": 205, "out": 3, "sec": 5, "vendor": 200, "demand": "high", "note": "Bomba de Fragmentação de Mithril (stun em área nv 35+, rende 3 bombas por craft!).", "reagents": [(3858, "Mithril Ore", 4), (4338, "Mageweave Cloth", 1), (7912, "Solid Stone", 4)]},
    {"spellId": 12597, "itemId": 10546, "nameEn": "Deadly Scope", "icon": "inv_misc_spyglass_02", "prof": "engineering", "skill": 210, "out": 1, "sec": 6, "vendor": 1500, "demand": "medium", "note": "+5 Dano em Arcos/Armas de Fogo nv 30+ usando Água-marinha.", "reagents": [(3858, "Mithril Ore", 3), (7909, "Aquamarine", 2), (4304, "Thick Leather", 2)]},
    {"spellId": 12607, "itemId": 10561, "nameEn": "Mithril Casing", "icon": "inv_gizmo_mithrilcasing_01", "prof": "engineering", "skill": 215, "out": 1, "sec": 4, "vendor": 400, "demand": "high", "note": "Caixa de Mithril — todo jogador precisa de 1 na missão do Macaco em Un'Goro (margem enorme na AH!).", "reagents": [(3858, "Mithril Ore", 3)]},
    {"spellId": 12615, "itemId": 10562, "nameEn": "Hi-Explosive Bomb", "icon": "inv_misc_bomb_07", "prof": "engineering", "skill": 235, "out": 2, "sec": 5, "vendor": 350, "demand": "high", "note": "Bomba de alto impacto para PvP e pulls em masmorras nv 40-55.", "reagents": [(3858, "Mithril Ore", 7), (4338, "Mageweave Cloth", 1), (7912, "Solid Stone", 6)]},
    {"spellId": 12620, "itemId": 10548, "nameEn": "Sniper Scope", "icon": "inv_misc_spyglass_03", "prof": "engineering", "skill": 240, "out": 1, "sec": 8, "vendor": 2500, "demand": "high", "note": "+7 Dano em Arcos/Armas de Fogo — melhor mira antes de Núcleo Derretido!", "reagents": [(3858, "Mithril Ore", 3), (7910, "Star Ruby", 1), (7911, "Truesilver Ore", 2)]},
    {"spellId": 19799, "itemId": 15993, "nameEn": "Thorium Grenade", "icon": "inv_misc_bomb_08", "prof": "engineering", "skill": 260, "out": 3, "sec": 6, "vendor": 400, "demand": "high", "note": "Granada de Tório (produz 3 unidades por craft) — alto giro em PvP/masmorras.", "reagents": [(10620, "Thorium Ore", 4), (12365, "Dense Stone", 6), (14047, "Runecloth", 4)]},

    # --- ENCHANTING (333) ---
    {"spellId": 14293, "itemId": 11287, "nameEn": "Lesser Magic Wand", "icon": "inv_staff_02", "prof": "enchanting", "skill": 10, "out": 1, "sec": 5, "vendor": 519, "demand": "high", "note": "1 Essência Mágica Menor + Lenha Simples -> Varinha nv 5 (vende muito rápido na AH e vale >5s no NPC!).", "reagents": [(10938, "Lesser Magic Essence", 1), (4470, "Simple Wood", 1)]},
    {"spellId": 14807, "itemId": 11288, "nameEn": "Greater Magic Wand", "icon": "inv_staff_07", "prof": "enchanting", "skill": 70, "out": 1, "sec": 5, "vendor": 1554, "demand": "high", "note": "1 Essência Mágica Maior + Lenha Simples -> Varinha nv 13 lendária de leveling (piso de 15s 54c no NPC!).", "reagents": [(10939, "Greater Magic Essence", 1), (4470, "Simple Wood", 1)]},
    {"spellId": 14809, "itemId": 11289, "nameEn": "Lesser Mystic Wand", "icon": "inv_staff_02", "prof": "enchanting", "skill": 155, "out": 1, "sec": 6, "vendor": 5611, "demand": "high", "note": "Varinha nv 26 excelente para Sacerdotes/Magos/Bruxos (piso garantido de ~56s no NPC!).", "reagents": [(11134, "Lesser Mystic Essence", 1), (11083, "Soul Dust", 1), (11291, "Star Wood", 1)]},
    {"spellId": 14810, "itemId": 11290, "nameEn": "Greater Mystic Wand", "icon": "inv_wand_07", "prof": "enchanting", "skill": 175, "out": 1, "sec": 6, "vendor": 7634, "demand": "high", "note": "Varinha nv 30 fortíssima (+DPS alto de leveling, piso de ~76s no NPC!).", "reagents": [(11135, "Greater Mystic Essence", 1), (11137, "Vision Dust", 1), (11291, "Star Wood", 1)]},
    {"spellId": 25126, "itemId": 20746, "nameEn": "Lesser Wizard Oil", "icon": "inv_potion_103", "prof": "enchanting", "skill": 200, "out": 1, "sec": 5, "vendor": 150, "demand": "high", "note": "3 Pós da Visão + 2 Estrangulalgas -> +16 Dano Mágico na arma (5 cargas, vende muito do nv 30 ao 55!).", "reagents": [(11137, "Vision Dust", 3), (3820, "Stranglekelp", 2), (3372, "Leaded Vial", 1)]},
    {"spellId": 25127, "itemId": 20747, "nameEn": "Lesser Mana Oil", "icon": "inv_potion_99", "prof": "enchanting", "skill": 250, "out": 1, "sec": 5, "vendor": 300, "demand": "high", "note": "3 Pós dos Sonhos + 2 Lótus Roxos -> +8 Mana/5s na arma (5 cargas, ótima demanda para Healers!).", "reagents": [(11176, "Dream Dust", 3), (8831, "Purple Lotus", 2), (8925, "Crystal Vial", 1)]},
    {"spellId": 17180, "itemId": 12655, "nameEn": "Enchanted Thorium Bar", "icon": "inv_ingot_eternium", "prof": "enchanting", "skill": 250, "out": 1, "sec": 6, "vendor": 600, "demand": "high", "note": "1 Barra de Tório + 3 Pós dos Sonhos -> Barra de Tório Encantado.", "reagents": [(10620, "Thorium Ore", 1), (11176, "Dream Dust", 3)]},
    {"spellId": 17181, "itemId": 12810, "nameEn": "Enchanted Leather", "icon": "inv_misc_rune_05", "prof": "enchanting", "skill": 250, "out": 1, "sec": 6, "vendor": 600, "demand": "high", "note": "1 Couro Rústico + 1 Essência Eterna Menor (ou Pós Ilusórios).", "reagents": [(8170, "Rugged Leather", 1), (16204, "Illusion Dust", 2)]},

    # --- COOKING (185) ---
    {"spellId": 2538, "itemId": 2679, "nameEn": "Charred Wolf Meat", "icon": "inv_misc_food_18", "prof": "cooking", "skill": 1, "out": 1, "sec": 3, "vendor": 10, "demand": "low", "note": "1 Carne de Lobo Fibrosa -> Carne de Lobo Tostada.", "reagents": [(2672, "Stringy Wolf Meat", 1)]},
    {"spellId": 2540, "itemId": 2681, "nameEn": "Roasted Boar Meat", "icon": "inv_misc_food_18", "prof": "cooking", "skill": 1, "out": 1, "sec": 3, "vendor": 10, "demand": "low", "note": "1 Pedaço de Carne de Javali -> Carne de Javali Assada.", "reagents": [(769, "Chunk of Boar Meat", 1)]},
    {"spellId": 8604, "itemId": 6888, "nameEn": "Herb Baked Egg", "icon": "inv_egg_02", "prof": "cooking", "skill": 1, "out": 1, "sec": 3, "vendor": 10, "demand": "medium", "note": "1 Ovo Pequeno + Temperos Suaves (+Espírito/Vigor inicial).", "reagents": [(6889, "Small Egg", 1), (2678, "Mild Spices", 1)]},
    {"spellId": 8238, "itemId": 6657, "nameEn": "Savory Deviate Delight", "icon": "inv_misc_monsterhead_04", "prof": "cooking", "skill": 85, "out": 1, "sec": 3, "vendor": 125, "demand": "high", "note": "Transforma em Ninja ou Pirata por 1h! Uma das receitas mais lucrativas de Culinária + Pesca.", "reagents": [(6522, "Deviate Fish", 1), (2678, "Mild Spices", 1)]},
    {"spellId": 25954, "itemId": 21072, "nameEn": "Smoked Sagefish", "icon": "inv_misc_fish_20", "prof": "cooking", "skill": 80, "out": 1, "sec": 3, "vendor": 20, "demand": "high", "note": "+3 Mana a cada 5s — excelente venda para magos/sacerdotes/bruxos upando.", "reagents": [(21071, "Raw Sagefish", 1), (2678, "Mild Spices", 1)]},
    {"spellId": 3377, "itemId": 3726, "nameEn": "Big Bear Steak", "icon": "inv_misc_food_47", "prof": "cooking", "skill": 110, "out": 1, "sec": 3, "vendor": 100, "demand": "medium", "note": "Carne de Urso + Temperos Picantes.", "reagents": [(3173, "Bear Meat", 1), (2692, "Hot Spices", 1)]},
    {"spellId": 3373, "itemId": 3665, "nameEn": "Curiously Tasty Omelet", "icon": "inv_egg_02", "prof": "cooking", "skill": 130, "out": 1, "sec": 3, "vendor": 150, "demand": "high", "note": "1 Ovo de Raptor + Temperos Picantes -> Comida +6 Vigor / +6 Espírito!", "reagents": [(3685, "Raptor Egg", 1), (2692, "Hot Spices", 1)]},
    {"spellId": 3380, "itemId": 3729, "nameEn": "Soothing Turtle Bisque", "icon": "inv_misc_bowl_01", "prof": "cooking", "skill": 175, "out": 1, "sec": 3, "vendor": 200, "demand": "high", "note": "+8 Vigor / +8 Espírito (também pedida em missão em Contraforte de Eira dos Montes!).", "reagents": [(3712, "Turtle Meat", 1), (3713, "Soothing Spices", 1)]},
    {"spellId": 4094, "itemId": 4457, "nameEn": "Barbecued Buzzard Wing", "icon": "inv_misc_food_18", "prof": "cooking", "skill": 175, "out": 1, "sec": 3, "vendor": 200, "demand": "high", "note": "+8 Vigor / +8 Espírito — muito comprada na AH para missão nos Ermos!", "reagents": [(3404, "Buzzard Wing", 1), (2692, "Hot Spices", 1)]},
    {"spellId": 15853, "itemId": 12213, "nameEn": "Carrion Surprise", "icon": "inv_misc_food_49", "prof": "cooking", "skill": 175, "out": 1, "sec": 3, "vendor": 200, "demand": "medium", "note": "1 Carne Misteriosa + Temperos Picantes (+8 Vigor / +8 Espírito).", "reagents": [(12037, "Mystery Meat", 1), (2692, "Hot Spices", 1)]},
    {"spellId": 15852, "itemId": 12212, "nameEn": "Jungle Stew", "icon": "inv_drink_17", "prof": "cooking", "skill": 175, "out": 2, "sec": 3, "vendor": 150, "demand": "medium", "note": "1 Carne de Tigre -> rende 2 Ensopados da Selva (+8 Vigor / +8 Espírito)!", "reagents": [(12202, "Tiger Meat", 1), (159, "Refreshing Spring Water", 1)]},
    {"spellId": 15851, "itemId": 12210, "nameEn": "Roast Raptor", "icon": "inv_misc_food_38", "prof": "cooking", "skill": 175, "out": 1, "sec": 3, "vendor": 200, "demand": "medium", "note": "1 Carne de Raptor + Temperos Picantes (+8 Vigor / +8 Espírito).", "reagents": [(12184, "Raptor Flesh", 1), (2692, "Hot Spices", 1)]},
    {"spellId": 10687, "itemId": 8364, "nameEn": "Mithril Head Trout", "icon": "inv_misc_fish_02", "prof": "cooking", "skill": 175, "out": 1, "sec": 3, "vendor": 50, "demand": "medium", "note": "Assa Truta Cabeça-de-mithril sem custo extra de reagente.", "reagents": [(8365, "Raw Mithril Head Trout", 1)]},
    {"spellId": 15856, "itemId": 12217, "nameEn": "Dragonbreath Chili", "icon": "inv_drink_17", "prof": "cooking", "skill": 200, "out": 1, "sec": 4, "vendor": 300, "demand": "high", "note": "Proc de sopro de fogo corpo a corpo! Super procurada por Guerreiros, Paladinos e Ladinos!", "reagents": [(12037, "Mystery Meat", 1), (4402, "Small Flame Sac", 1), (2692, "Hot Spices", 1)]},
    {"spellId": 7755, "itemId": 6887, "nameEn": "Spotted Yellowtail", "icon": "inv_misc_fish_01", "prof": "cooking", "skill": 225, "out": 1, "sec": 3, "vendor": 80, "demand": "medium", "note": "Comida nv 35 sem custo de tempero.", "reagents": [(4603, "Raw Spotted Yellowtail", 1)]},
    {"spellId": 20626, "itemId": 16766, "nameEn": "Undermine Clam Chowder", "icon": "inv_drink_17", "prof": "cooking", "skill": 225, "out": 2, "sec": 4, "vendor": 150, "demand": "medium", "note": "Usa Mariscos Boca-grande (Carne de Marisco Picante) -> rende 2 unidades!", "reagents": [(7973, "Big-mouth Clam", 2), (2692, "Hot Spices", 1), (1179, "Ice Cold Milk", 1)]},
    {"spellId": 15855, "itemId": 12218, "nameEn": "Monster Omelet", "icon": "inv_misc_food_06", "prof": "cooking", "skill": 225, "out": 1, "sec": 4, "vendor": 350, "demand": "high", "note": "1 Ovo Gigante + 2 Temperos Calmantes -> +12 Vigor / +12 Espírito.", "reagents": [(12207, "Giant Egg", 1), (3713, "Soothing Spices", 2)]},
    {"spellId": 22480, "itemId": 18045, "nameEn": "Tender Wolf Steak", "icon": "inv_misc_food_47", "prof": "cooking", "skill": 225, "out": 1, "sec": 4, "vendor": 350, "demand": "high", "note": "1 Carne de Lobo Tenra + Temperos Calmantes -> +12 Vigor / +12 Espírito (excelente saída!).", "reagents": [(12208, "Tender Wolf Meat", 1), (3713, "Soothing Spices", 1)]},
    {"spellId": 18242, "itemId": 13929, "nameEn": "Hot Smoked Bass", "icon": "inv_misc_fish_03", "prof": "cooking", "skill": 240, "out": 1, "sec": 4, "vendor": 150, "demand": "medium", "note": "+10 Espírito usando Robalo de Verão Cru.", "reagents": [(13756, "Raw Summer Bass", 1), (2692, "Hot Spices", 2)]},
    {"spellId": 18240, "itemId": 13928, "nameEn": "Grilled Squid", "icon": "inv_misc_fish_13", "prof": "cooking", "skill": 240, "out": 1, "sec": 4, "vendor": 200, "demand": "high", "note": "+10 Agilidade (comida BiS de Ladino e Caçador!).", "reagents": [(13755, "Winter Squid", 1), (3713, "Soothing Spices", 1)]},
    {"spellId": 18243, "itemId": 13931, "nameEn": "Nightfin Soup", "icon": "inv_drink_17", "prof": "cooking", "skill": 250, "out": 1, "sec": 4, "vendor": 200, "demand": "high", "note": "+8 Mana a cada 5s (comida BiS de Healer em raids!).", "reagents": [(13759, "Raw Nightfin Snapper", 1), (159, "Refreshing Spring Water", 1)]},
    {"spellId": 18244, "itemId": 13932, "nameEn": "Poached Sunscale Salmon", "icon": "inv_misc_fish_19", "prof": "cooking", "skill": 250, "out": 1, "sec": 4, "vendor": 180, "demand": "medium", "note": "+6 Vida a cada 5s (zero custo de tempero!).", "reagents": [(13760, "Raw Sunscale Salmon", 1)]},
    {"spellId": 25955, "itemId": 21217, "nameEn": "Sagefish Delight", "icon": "inv_misc_fish_21", "prof": "cooking", "skill": 275, "out": 1, "sec": 4, "vendor": 100, "demand": "high", "note": "+6 Mana a cada 5s — super procurado por healers e casters!", "reagents": [(21153, "Raw Greater Sagefish", 1), (2692, "Hot Spices", 1)]},
    {"spellId": 18246, "itemId": 13934, "nameEn": "Mightfish Steak", "icon": "inv_misc_food_47", "prof": "cooking", "skill": 275, "out": 1, "sec": 4, "vendor": 220, "demand": "high", "note": "+10 Vigor para Tanks!", "reagents": [(13754, "Raw Glossy Mightfish", 1), (2692, "Hot Spices", 1), (3713, "Soothing Spices", 1)]},
    {"spellId": 24801, "itemId": 20452, "nameEn": "Smoked Desert Dumplings", "icon": "inv_misc_food_64", "prof": "cooking", "skill": 285, "out": 1, "sec": 4, "vendor": 250, "demand": "high", "note": "+20 Força (comida BiS de Guerreiro!).", "reagents": [(20424, "Sandworm Meat", 1), (3713, "Soothing Spices", 1)]},

    # --- FIRST AID (129) ---
    {"spellId": 3275, "itemId": 1251, "nameEn": "Linen Bandage", "icon": "inv_misc_bandage_15", "prof": "first-aid", "skill": 1, "out": 1, "sec": 1, "vendor": 10, "demand": "low", "note": "1 Pano de Linho -> Bandagem de Linho.", "reagents": [(2589, "Linen Cloth", 1)]},
    {"spellId": 3276, "itemId": 2581, "nameEn": "Heavy Linen Bandage", "icon": "inv_misc_bandage_18", "prof": "first-aid", "skill": 40, "out": 1, "sec": 2, "vendor": 20, "demand": "low", "note": "2 Panos de Linho -> Bandagem de Linho Pesada.", "reagents": [(2589, "Linen Cloth", 2)]},
    {"spellId": 3277, "itemId": 3530, "nameEn": "Wool Bandage", "icon": "inv_misc_bandage_14", "prof": "first-aid", "skill": 80, "out": 1, "sec": 2, "vendor": 28, "demand": "low", "note": "1 Pano de Lã -> Bandagem de Lã.", "reagents": [(2592, "Wool Cloth", 1)]},
    {"spellId": 3278, "itemId": 3531, "nameEn": "Heavy Wool Bandage", "icon": "inv_misc_bandage_17", "prof": "first-aid", "skill": 115, "out": 1, "sec": 2, "vendor": 57, "demand": "medium", "note": "2 Panos de Lã -> vale 57c no NPC (se o Pano de Lã cair abaixo de 28c na AH, vira ouro garantido no NPC!).", "reagents": [(2592, "Wool Cloth", 2)]},
    {"spellId": 7935, "itemId": 6453, "nameEn": "Strong Anti-Venom", "icon": "inv_misc_slime_01", "prof": "first-aid", "skill": 130, "out": 1, "sec": 2, "vendor": 70, "demand": "high", "note": "1 Bolsa de Veneno Grande -> Antiveneno Forte (remove venenos até nv 35 sem cooldown de poção!).", "reagents": [(1288, "Large Venom Sac", 1)]},
    {"spellId": 7928, "itemId": 6450, "nameEn": "Silk Bandage", "icon": "inv_misc_bandage_01", "prof": "first-aid", "skill": 150, "out": 1, "sec": 2, "vendor": 200, "demand": "medium", "note": "1 Pano de Seda -> Bandagem de Seda (vale 2s no NPC contra 1s 50c do Pano de Seda bruto!).", "reagents": [(4306, "Silk Cloth", 1)]},
    {"spellId": 7929, "itemId": 6451, "nameEn": "Heavy Silk Bandage", "icon": "inv_misc_bandage_02", "prof": "first-aid", "skill": 180, "out": 1, "sec": 2, "vendor": 400, "demand": "high", "note": "2 Panos de Seda -> Bandagem de Seda Pesada (piso garantido de 4s no NPC: +33% sobre vender Seda no NPC!).", "reagents": [(4306, "Silk Cloth", 2)]},
    {"spellId": 10840, "itemId": 8544, "nameEn": "Mageweave Bandage", "icon": "inv_misc_bandage_19", "prof": "first-aid", "skill": 210, "out": 1, "sec": 2, "vendor": 300, "demand": "medium", "note": "1 Pano de Tecido Mágico -> vale 3s no NPC.", "reagents": [(4338, "Mageweave Cloth", 1)]},
    {"spellId": 10841, "itemId": 8545, "nameEn": "Heavy Mageweave Bandage", "icon": "inv_misc_bandage_20", "prof": "first-aid", "skill": 240, "out": 1, "sec": 2, "vendor": 600, "demand": "high", "note": "2 Panos de Tecido Mágico -> vale 6s no NPC (excelente piso mínimo quando Mageweave cai para <3s na AH!).", "reagents": [(4338, "Mageweave Cloth", 2)]},
    {"spellId": 18629, "itemId": 14529, "nameEn": "Runecloth Bandage", "icon": "inv_misc_bandage_11", "prof": "first-aid", "skill": 260, "out": 1, "sec": 2, "vendor": 500, "demand": "medium", "note": "1 Pano Rúnico -> vale 5s no NPC.", "reagents": [(14047, "Runecloth", 1)]},
    {"spellId": 18630, "itemId": 14530, "nameEn": "Heavy Runecloth Bandage", "icon": "inv_misc_bandage_12", "prof": "first-aid", "skill": 290, "out": 1, "sec": 2, "vendor": 1000, "demand": "high", "note": "2 Panos Rúnicos -> vale 10s no NPC e vende muito para classes sem cura!", "reagents": [(14047, "Runecloth", 2)]},
    {"spellId": 23787, "itemId": 19440, "nameEn": "Powerful Anti-Venom", "icon": "inv_drink_14", "prof": "first-aid", "skill": 300, "out": 1, "sec": 2, "vendor": 125, "demand": "high", "note": "1 Bolsa de Veneno Enorme -> Antiveneno Poderoso (remove Picada de Víbora de Caçador em PvP sem gastar CD de poção!).", "reagents": [(19441, "Huge Venom Sac", 1)]},
]


def build_database() -> dict[str, Any]:
    ptbr = load_ptbr_names()
    codex_items, codex_npcs, zones_en = load_codex_data()
    gather_data = load_gather_data()
    vendor_cache = load_vendor_sell_cache()
    guide_crafts = load_guide_crafts()

    def item_pt(iid: int, fallback: str) -> str:
        return ptbr["item"].get(iid) or fallback

    def npc_pt(nid: int, fallback: str) -> str:
        return ptbr["npc"].get(nid) or fallback

    def zone_pt(zid: int) -> str:
        return (UIMAP_PTBR.get(zid) or ptbr["map"].get(zid) or zones_en.get(zid) or f"Zona {zid}").strip()

    def zone_en(zid: int) -> str:
        return zones_en.get(zid) or f"Zone {zid}"

    materials_out: list[dict[str, Any]] = []
    known_mat_ids: set[int] = set()

    for m in CURATED_MATERIALS:
        iid = m["itemId"]
        known_mat_ids.add(iid)
        c_item = codex_items.get(iid, {})
        name_en = c_item.get("nameEn") or m["nameEn"]
        name_pt = item_pt(iid, name_en)
        qual = c_item.get("quality", 1)
        v_sell = vendor_cache.get(iid, m.get("vendor", 0))
        sources_out: list[dict[str, Any]] = []

        node_name = m.get("node")
        rarity = m.get("extraRarity")
        route_quality = "moderate"
        base_comp = "medium"

        if node_name and node_name in gather_data:
            ginfo = gather_data[node_name]
            total_spawns = ginfo["totalSpawns"]
            ranked_zones = sorted(ginfo["zones"].items(), key=lambda kv: len(kv[1]), reverse=True)[:4]
            for zid, pts in ranked_zones:
                spread = compute_spread_score(pts)
                z_min, z_max, z_comp = ZONE_LEVELS.get(zid, (m["lvl"], min(60, m["lvl"] + 8), "medium"))
                count = len(pts)
                # Realistic nodes harvested per hour based on node count and loop tightness
                if m["prof"] == "fishing":
                    actions_hr = 95 if count >= 10 else 75
                else:
                    raw_nodes_hr = min(68.0, max(12.0, count * 1.15 - spread * 0.9))
                    if rarity == "very_rare":
                        raw_nodes_hr = 2.5 if iid == 13468 else 22.0
                    elif rarity == "rare":
                        raw_nodes_hr = min(raw_nodes_hr, 24.0)
                    actions_hr = round(raw_nodes_hr, 1)

                cx, cy = pts[0]
                sources_out.append({
                    "type": "fishing_pool" if m["prof"] == "fishing" else ("herb_node" if m["prof"] == "herbalism" else "ore_vein"),
                    "targetId": iid,
                    "namePt": name_pt if m["prof"] != "fishing" else f"Cardume ({name_pt})",
                    "nameEn": node_name,
                    "zoneId": zid,
                    "zoneNamePt": zone_pt(zid),
                    "zoneNameEn": zone_en(zid),
                    "minLevel": z_min,
                    "maxLevel": z_max,
                    "requiredSkill": m["skill"],
                    "yieldPerAction": m["yield"],
                    "actionsPerHour": actions_hr,
                    "spawnCount": count,
                    "spreadScore": spread,
                    "coordsHint": f"{cx:.0f}, {cy:.0f}",
                    "factionHint": "Horde" if zid in (1411, 1412, 1413, 1420, 1421) else ("Alliance" if zid in (1426, 1429, 1432, 1436, 1438, 1439) else "Both"),
                })

            if not rarity:
                if total_spawns >= 450:
                    rarity = "common"
                elif total_spawns >= 180:
                    rarity = "uncommon"
                elif total_spawns >= 55:
                    rarity = "rare"
                else:
                    rarity = "very_rare"

            if sources_out:
                best_s = sources_out[0]
                if best_s["spreadScore"] <= 6.8 and best_s["spawnCount"] >= 20:
                    route_quality = "compact"
                elif best_s["spreadScore"] <= 12.5 and best_s["spawnCount"] >= 10:
                    route_quality = "moderate"
                else:
                    route_quality = "spread"
                base_comp = ZONE_LEVELS.get(best_s["zoneId"], (1, 60, "medium"))[2]

        elif "skinTargets" in m:
            for npc_id, zid in m["skinTargets"]:
                npc = codex_npcs.get(npc_id, {})
                n_en = npc.get("nameEn", f"Beast #{npc_id}")
                n_pt = npc_pt(npc_id, n_en)
                pts = npc.get("zoneSpawns", {}).get(zid, [])
                spread = compute_spread_score(pts) if pts else 5.5
                min_l = npc.get("level", m["lvl"])
                max_l = npc.get("levelMax", min_l + 2)
                elite = npc.get("elite", False)
                kills_hr = 22.0 if elite else (135.0 if min_l <= 25 else (115.0 if min_l <= 45 else 95.0))
                coords_hint = f"{pts[0][0]:.0f}, {pts[0][1]:.0f}" if pts else None
                sources_out.append({
                    "type": "monster_skin",
                    "targetId": npc_id,
                    "namePt": n_pt + (" (Elite)" if elite else ""),
                    "nameEn": n_en,
                    "zoneId": zid,
                    "zoneNamePt": zone_pt(zid),
                    "zoneNameEn": zone_en(zid),
                    "minLevel": min_l,
                    "maxLevel": max_l,
                    "requiredSkill": m["skill"],
                    "yieldPerAction": m["yield"],
                    "actionsPerHour": kills_hr,
                    "spawnCount": max(len(pts), 8),
                    "spreadScore": spread,
                    "coordsHint": coords_hint,
                    "factionHint": "Horde" if zid in (1411, 1412, 1413, 1420, 1421) else ("Alliance" if zid in (1426, 1429, 1432, 1436, 1438, 1439) else "Both"),
                })
            if not rarity:
                rarity = "common" if m["yield"] >= 0.8 else ("uncommon" if m["yield"] >= 0.13 else "rare")
            route_quality = "dungeon_or_elite" if iid == 15417 else "compact"
            base_comp = "extreme" if iid == 15417 else "low"

        else:
            # Direct monster drops from Polestar_Codex!
            drops = c_item.get("drops", [])
            scored_drops: list[tuple[float, dict[str, Any], int, float]] = []
            for npc_id, chance in drops:
                npc = codex_npcs.get(npc_id)
                if not npc or npc["elite"] or npc["rare"] or npc["instance"]:
                    continue
                for zid, pts in npc["zoneSpawns"].items():
                    if len(pts) < 3:
                        continue
                    score = (chance / 100.0) * min(len(pts), 25)
                    scored_drops.append((score, npc, zid, chance))
            scored_drops.sort(key=lambda x: x[0], reverse=True)
            seen_zones: set[int] = set()
            for _, npc, zid, chance in scored_drops:
                if zid in seen_zones and len(sources_out) >= 2:
                    continue
                seen_zones.add(zid)
                pts = npc["zoneSpawns"][zid]
                spread = compute_spread_score(pts)
                min_l = npc["level"]
                kills_hr = 130.0 if min_l <= 25 else (110.0 if min_l <= 45 else 92.0)
                eff_yield = round(max(m["yield"], min(1.8, (chance / 100.0) * 1.6)), 2) if chance >= 15 else round(chance / 100.0, 3)
                sources_out.append({
                    "type": "monster_drop",
                    "targetId": npc["id"],
                    "namePt": npc_pt(npc["id"], npc["nameEn"]),
                    "nameEn": npc["nameEn"],
                    "zoneId": zid,
                    "zoneNamePt": zone_pt(zid),
                    "zoneNameEn": zone_en(zid),
                    "minLevel": min_l,
                    "maxLevel": npc["levelMax"],
                    "requiredSkill": m["skill"],
                    "yieldPerAction": eff_yield if eff_yield > 0 else m["yield"],
                    "actionsPerHour": kills_hr,
                    "spawnCount": len(pts),
                    "spreadScore": spread,
                    "coordsHint": f"{pts[0][0]:.0f}, {pts[0][1]:.0f}",
                    "factionHint": "Both",
                })
                if len(sources_out) >= 3:
                    break

            if not sources_out and m["prof"] == "enchanting":
                is_shard = "Shard" in m["nameEn"]
                is_essence = "Essence" in m["nameEn"]
                de_per_hr = 3.5 if is_shard else (8.5 if is_essence else 12.0)
                sources_out.append({
                    "type": "monster_drop",
                    "targetId": iid,
                    "namePt": "Desencantar itens azuis de masmorra" if is_shard else "Desencantar itens verdes da faixa",
                    "nameEn": "Disenchant dungeon blue items" if is_shard else "Disenchant green gear",
                    "zoneId": 1454,
                    "zoneNamePt": "Masmorras da Faixa" if is_shard else "Qualquer Zona / Craft Verde",
                    "zoneNameEn": "Bracket Dungeons" if is_shard else "Any Zone / Crafted Greens",
                    "minLevel": m["lvl"],
                    "maxLevel": min(60, m["lvl"] + 8),
                    "requiredSkill": m["skill"],
                    "yieldPerAction": m["yield"],
                    "actionsPerHour": de_per_hr,
                    "spawnCount": 20,
                    "spreadScore": 4.0,
                    "factionHint": "Both",
                })

            if not rarity:
                rarity = "common" if m["yield"] >= 0.4 else ("uncommon" if m["yield"] >= 0.12 else "rare")
            if sources_out:
                route_quality = "compact" if sources_out[0]["spreadScore"] <= 7.5 else "moderate"
                base_comp = ZONE_LEVELS.get(sources_out[0]["zoneId"], (1, 60, "medium"))[2]

        rarity = rarity or "common"
        rarity_notes = {
            "common": "Abundante no mapa — você encontra o tempo todo sem precisar procurar muito.",
            "uncommon": "Frequência moderada — aparece regularmente na rota ou como proc secundário.",
            "rare": "Material raro / poucos pontos de spawn — vale colher junto com outros recursos da mesma zona.",
            "very_rare": "Raridade extrema — poucos spawns e tempo de renascimento longo; altíssimo valor unitário.",
        }
        route_notes = {
            "compact": "Rota compacta e otimizada: pontos próximos entre si, quase zero caminhada perdida.",
            "moderate": "Rota equilibrada: exige circular pela zona, mas mantém ritmo constante de coleta.",
            "spread": "Rota espalhada: pontos distantes ou em cavernas; menos eficiente se for buscar só esse item.",
            "dungeon_or_elite": "Alvos Elite / área perigosa: exige personagem bem equipado ou nível adequado.",
        }
        comp_notes = {
            "low": "Baixa concorrência de outros jogadores — farm tranquilo e previsível.",
            "medium": "Movimento moderado de jogadores na zona; bom equilíbrio entre paz e lucro.",
            "high": "Zona visada por coletores em horários de pico — prefira camadas/horários alternativos.",
            "extreme": "Disputa intensa no servidor! Muita gente patrulhando os spawns pelo alto valor em ouro.",
        }

        materials_out.append({
            "itemId": iid,
            "namePt": name_pt,
            "nameEn": name_en,
            "icon": m["icon"],
            "quality": qual,
            "professionId": m["prof"],
            "usedByProfessions": m["usedBy"],
            "requiredSkill": m["skill"],
            "recommendedCharLevel": m["lvl"],
            "vendorSellCopper": v_sell,
            "isDirectGather": True,
            "rarity": rarity,
            "routeQuality": route_quality,
            "baseCompetition": base_comp,
            "rarityNotePt": m.get("extraNote") or rarity_notes[rarity],
            "routeNotePt": route_notes[route_quality],
            "competitionNotePt": comp_notes[base_comp],
            "bestSources": sources_out,
        })

    # Build recipes list (Curated high-signal recipes + Polestar_Guides recipes)
    recipes_out: list[dict[str, Any]] = []
    seen_recipe_keys: set[tuple[str, int]] = set()

    for r in CURATED_RECIPES:
        iid = r["itemId"]
        key = (r["prof"], iid)
        seen_recipe_keys.add(key)
        c_item = codex_items.get(iid, {})
        name_en = c_item.get("nameEn") or r["nameEn"]
        name_pt = item_pt(iid, name_en)
        v_sell = vendor_cache.get(iid, r["vendor"])
        reags = []
        for r_iid, r_en, r_cnt in r["reagents"]:
            v_buy = UNLIMITED_VENDOR_REAGENTS.get(r_iid) or codex_items.get(r_iid, {}).get("vendorBuy")
            reags.append({
                "itemId": r_iid,
                "namePt": item_pt(r_iid, r_en),
                "nameEn": r_en,
                "count": r_cnt,
                **({"vendorBuyCopper": v_buy} if v_buy else {}),
            })
        recipes_out.append({
            "spellId": r["spellId"],
            "itemId": iid,
            "namePt": name_pt,
            "nameEn": name_en,
            "icon": r["icon"],
            "quality": c_item.get("quality", 1),
            "professionId": r["prof"],
            "requiredSkill": r["skill"],
            "outputCount": r["out"],
            "craftSeconds": r["sec"],
            "vendorSellCopper": v_sell,
            "reagents": reags,
            **({"cooldownHours": r["cdHours"]} if r.get("cdHours") else {}),
            "demandTier": r["demand"],
            "demandNotePt": r["note"],
        })

    # Merge additional Polestar_Guides profession crafts so leveling/Forever crafts are also covered
    prof_default_icons = {p["id"]: p["icon"] for p in PROFESSIONS_META}
    for gc in guide_crafts:
        prof_id = SKILLLINE_TO_PROF.get(gc["skillLine"])
        if not prof_id:
            continue
        iid = gc["itemId"]
        key = (prof_id, iid)
        if key in seen_recipe_keys:
            continue
        seen_recipe_keys.add(key)
        c_item = codex_items.get(iid, {})
        name_en = c_item.get("nameEn") or gc["nameEn"]
        name_pt = item_pt(iid, name_en)
        v_sell = vendor_cache.get(iid, 0)
        reags = []
        for rg in gc["reagents"]:
            r_iid = rg["itemId"]
            v_buy = UNLIMITED_VENDOR_REAGENTS.get(r_iid) or codex_items.get(r_iid, {}).get("vendorBuy")
            reags.append({
                "itemId": r_iid,
                "namePt": item_pt(r_iid, rg["nameEn"]),
                "nameEn": rg["nameEn"],
                "count": rg["count"],
                **({"vendorBuyCopper": v_buy} if v_buy else {}),
            })
        recipes_out.append({
            "spellId": gc["spellId"],
            "itemId": iid,
            "namePt": name_pt,
            "nameEn": name_en,
            "icon": prof_default_icons.get(prof_id, "inv_misc_gear_01"),
            "quality": c_item.get("quality", 1),
            "professionId": prof_id,
            "requiredSkill": gc["requiredSkill"],
            "outputCount": 1,
            "craftSeconds": 5,
            "vendorSellCopper": v_sell,
            "reagents": reags,
            "demandTier": "medium",
            "demandNotePt": "Receita da trilha de progressão do WoW Forever — compare o preço na AH/NPC contra vender os materiais brutos.",
        })

    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "gameBuild": "WoW Forever 1.60.1",
        "professions": PROFESSIONS_META,
        "materials": materials_out,
        "recipes": recipes_out,
    }


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = build_database()
    OUT_PATH.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Extracted {len(db['professions'])} professions, "
        f"{len(db['materials'])} direct materials, "
        f"{len(db['recipes'])} recipes -> {OUT_PATH}"
    )


if __name__ == "__main__":
    main()
