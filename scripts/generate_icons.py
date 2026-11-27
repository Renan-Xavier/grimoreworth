from __future__ import annotations

import sys
from collections import deque
from pathlib import Path
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_PUBLIC_PNG = PROJECT_ROOT / "public" / "wow-forever-crest.png"
OUT_APP_ICON = PROJECT_ROOT / "src" / "app" / "icon.png"
OUT_FAVICON = PROJECT_ROOT / "public" / "favicon.ico"
OUT_EXE_ICO = PROJECT_ROOT / "packaging" / "Grimoreworth.ico"
SRC_IMAGE = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_PUBLIC_PNG


def is_checkerboard_pixel(r: int, g: int, b: int) -> bool:
    """
    Matches the neutral/cool white & light-gray fake transparency checkerboard
    while NOT matching the warm ivory/champagne gold fill of 'FOREVER' (where R > B + 6).
    """
    spread = max(r, g, b) - min(r, g, b)
    # Neutral/slightly-cool light pixels (white ~254,255,255 or light gray ~237,237,239)
    if min(r, g, b) >= 218 and spread <= 10 and (r - b) <= 5:
        return True
    return False


def extract_clean_crest() -> Image.Image:
    raw_im = Image.open(SRC_IMAGE).convert("RGBA")
    rw, rh = raw_im.size
    # Pre-crop 10px off all 4 sides to discard the screenshot capture window border lines
    im = raw_im.crop((10, 8, rw - 10, rh - 8))
    w, h = im.size
    px = im.load()

    # 1. Seed BFS from all 4 outer borders
    margin = 2
    bg_mask = [[False] * h for _ in range(w)]
    q: deque[tuple[int, int]] = deque()

    for x in range(w):
        for y in range(h):
            if x < margin or x >= w - margin or y < margin or y >= h - margin:
                r, g, b, _ = px[x, y]
                if is_checkerboard_pixel(r, g, b):
                    bg_mask[x][y] = True
                    q.append((x, y))

    # 2. Flood-fill exterior checkerboard from the borders
    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)]
    while q:
        cx, cy = q.popleft()
        for dx, dy in dirs:
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < w and 0 <= ny < h and not bg_mask[nx][ny]:
                r, g, b, _ = px[nx, ny]
                if is_checkerboard_pixel(r, g, b):
                    bg_mask[nx][ny] = True
                    q.append((nx, ny))

    # 3. Also detect any enclosed checkerboard holes (e.g. inside 'R' counter)
    # An enclosed hole is a connected component of `is_checkerboard_pixel` that contains
    # BOTH white (>=250) and gray (232..244) checkerboard tiles.
    visited = [[False] * h for _ in range(w)]
    for x in range(margin, w - margin):
        for y in range(margin, h - margin):
            if bg_mask[x][y] or visited[x][y]:
                continue
            r0, g0, b0, _ = px[x, y]
            if not is_checkerboard_pixel(r0, g0, b0):
                continue
            comp: list[tuple[int, int]] = []
            cq: deque[tuple[int, int]] = deque([(x, y)])
            visited[x][y] = True
            has_white = False
            has_gray = False
            while cq:
                cx, cy = cq.popleft()
                comp.append((cx, cy))
                cr, cg, cb, _ = px[cx, cy]
                lum = (cr + cg + cb) / 3.0
                if lum >= 250:
                    has_white = True
                elif 230 <= lum <= 245:
                    has_gray = True
                for dx, dy in dirs[:4]:
                    nx, ny = cx + dx, cy + dy
                    if (
                        margin <= nx < w - margin
                        and margin <= ny < h - margin
                        and not bg_mask[nx][ny]
                        and not visited[nx][ny]
                    ):
                        nr, ng, nb, _ = px[nx, ny]
                        if is_checkerboard_pixel(nr, ng, nb):
                            visited[nx][ny] = True
                            cq.append((nx, ny))
            if has_white and has_gray and len(comp) >= 12:
                for cx, cy in comp:
                    bg_mask[cx][cy] = True

    # 4. Apply alpha and decontaminate 1px anti-aliased edge halo
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out_px = out.load()

    for x in range(w):
        for y in range(h):
            if bg_mask[x][y]:
                out_px[x, y] = (0, 0, 0, 0)
                continue
            r, g, b, _ = px[x, y]
            # Count transparent neighbors to soften JPEG anti-aliased fringe
            trans_neighbors = 0
            for dx, dy in dirs:
                nx, ny = x + dx, y + dy
                if not (0 <= nx < w and 0 <= ny < h) or bg_mask[nx][ny]:
                    trans_neighbors += 1
            if trans_neighbors > 0:
                lum = (r + g + b) / 3.0
                spread = max(r, g, b) - min(r, g, b)
                # Pale neutral JPEG fringe right next to background -> fade & darken slightly toward bronze
                if lum > 195 and spread < 26 and (r - b) < 15:
                    alpha = max(0, int(255 * (1.0 - (lum - 165) / 90.0)))
                    out_px[x, y] = (int(r * 0.72), int(g * 0.65), int(b * 0.55), alpha)
                elif trans_neighbors >= 5:
                    out_px[x, y] = (r, g, b, 185)
                else:
                    out_px[x, y] = (r, g, b, 240)
            else:
                out_px[x, y] = (r, g, b, 255)

    # 5. Tight crop to bounding box and center on a square canvas
    bbox = out.getbbox()
    if not bbox:
        raise RuntimeError("Empty bounding box after background removal")
    cropped = out.crop(bbox)
    cw, ch = cropped.size
    side = max(cw, ch)
    pad = int(round(side * 0.03))
    canvas_side = side + pad * 2
    square = Image.new("RGBA", (canvas_side, canvas_side), (0, 0, 0, 0))
    square.paste(cropped, ((canvas_side - cw) // 2, (canvas_side - ch) // 2), cropped)
    return square


def main() -> None:
    if SRC_IMAGE == OUT_PUBLIC_PNG and OUT_PUBLIC_PNG.exists():
        square = Image.open(OUT_PUBLIC_PNG).convert("RGBA")
    else:
        square = extract_clean_crest()

    OUT_PUBLIC_PNG.parent.mkdir(parents=True, exist_ok=True)
    OUT_APP_ICON.parent.mkdir(parents=True, exist_ok=True)
    OUT_EXE_ICO.parent.mkdir(parents=True, exist_ok=True)

    png_512 = square.resize((512, 512), Image.Resampling.LANCZOS)
    png_256 = square.resize((256, 256), Image.Resampling.LANCZOS)
    png_128 = square.resize((128, 128), Image.Resampling.LANCZOS)

    png_512.save(OUT_PUBLIC_PNG, format="PNG")
    png_128.save(OUT_APP_ICON, format="PNG")

    ico_sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    png_256.save(OUT_EXE_ICO, format="ICO", sizes=ico_sizes)
    png_256.save(OUT_FAVICON, format="ICO", sizes=[(64, 64), (32, 32), (16, 16)])

    print(f"Generated: {OUT_PUBLIC_PNG} ({OUT_PUBLIC_PNG.stat().st_size} bytes)")
    print(f"Generated: {OUT_EXE_ICO} ({OUT_EXE_ICO.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
