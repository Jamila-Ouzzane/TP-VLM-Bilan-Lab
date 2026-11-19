"""Part A - document understanding & preprocessing.

PDF -> PNG pages (200 DPI) with:
  1. anonymisation: identity header (company name, tax id) blacked out IN THE PIXELS.
     The PDF's own black boxes are only drawn on top of a text layer that still holds the
     name, so we never send the PDF itself, only freshly rendered + masked PNGs.
  2. cleaning: grayscale, deskew, contrast (CLAHE), crop to the table.
  3. strips: the table cut into horizontal bands, each with the column header repeated,
     so that small local VLMs see fewer rows at a time (fights row-shift errors).
  4. a synthetic degraded scan (rotation, blur, noise, JPEG) for robustness tests.

Usage:  python -m src.preprocess [--pdf data/pdf/bilan_group_9.pdf] [--strips 3]
"""
from __future__ import annotations

import argparse
import json

import cv2
import numpy as np
import pymupdf

from .config import DPI, IMG_DIR, PDF_DIR

# Identity zone: words in the top-left header (company name line + "ARTICLE IS : n").
# Expressed in PDF points on an A4 page; the "BILAN ( ACTIF )" title starts at x~250.
ID_ZONE_MAX_X_PT = 240
ID_ZONE_MAX_Y_PT = 80
FALLBACK_ZONE = (0.0, 0.0, 0.40, 0.10)  # fractions of W/H, used when there is no text layer


# ----------------------------------------------------------------------------- render + mask
def render_masked(page: pymupdf.Page, dpi: int = DPI) -> tuple[np.ndarray, list]:
    """Render a page to an RGB array and black out the identity zone."""
    zoom = dpi / 72
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, 3).copy()

    boxes = []
    for x0, y0, x1, y1, *_ in page.get_text("words"):
        if x0 < ID_ZONE_MAX_X_PT and y1 < ID_ZONE_MAX_Y_PT:
            boxes.append((x0 - 4, y0 - 4, x1 + 4, y1 + 4))
    if not boxes:  # scanned page: no text layer -> fixed zone
        W, H = page.rect.width, page.rect.height
        fx0, fy0, fx1, fy1 = FALLBACK_ZONE
        boxes = [(fx0 * W, fy0 * H, fx1 * W, fy1 * H)]
    for x0, y0, x1, y1 in boxes:
        cv2.rectangle(img, (int(x0 * zoom), int(y0 * zoom)), (int(x1 * zoom), int(y1 * zoom)),
                      (0, 0, 0), thickness=-1)
    return img, [[round(v, 1) for v in b] for b in boxes]


# ----------------------------------------------------------------------------- cleaning
def deskew(gray: np.ndarray) -> tuple[np.ndarray, float]:
    """Estimate skew from long horizontal table lines and rotate it away."""
    edges = cv2.Canny(gray, 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 1800, threshold=200,
                            minLineLength=gray.shape[1] // 3, maxLineGap=10)
    if lines is None:
        return gray, 0.0
    angles = [np.degrees(np.arctan2(y2 - y1, x2 - x1)) for x1, y1, x2, y2 in lines.reshape(-1, 4).astype(float)]
    angles = [a for a in angles if abs(a) < 10]
    if not angles:
        return gray, 0.0
    angle = float(np.median(angles))
    if abs(angle) < 0.05:
        return gray, angle
    h, w = gray.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(gray, M, (w, h), flags=cv2.INTER_CUBIC, borderValue=255), angle


def horizontal_lines(gray: np.ndarray, min_frac: float = 0.5) -> list[int]:
    """y positions of table rules spanning at least min_frac of the width."""
    bw = cv2.adaptiveThreshold(255 - gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 15, -2)
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (gray.shape[1] // 4, 1))
    hor = cv2.morphologyEx(bw, cv2.MORPH_OPEN, k)
    rows = np.where((hor > 0).sum(axis=1) > min_frac * gray.shape[1])[0]
    ys, last = [], -10
    for y in rows:  # merge adjacent pixel rows into one rule
        if y - last > 3:
            ys.append(int(y))
        last = y
    return ys


def table_bbox(gray: np.ndarray) -> tuple[int, int, int, int]:
    """Bounding box of the main table (largest dark region)."""
    bw = (gray < 200).astype(np.uint8)
    cnts, _ = cv2.findContours(bw, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    x, y, w, h = cv2.boundingRect(max(cnts, key=cv2.contourArea))
    return x, y, w, h


def clean(img_rgb: np.ndarray) -> tuple[np.ndarray, dict]:
    gray = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)
    gray, angle = deskew(gray)
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    return gray, {"skew_deg": round(angle, 3)}


# ----------------------------------------------------------------------------- strips
def make_strips(gray: np.ndarray, n: int) -> tuple[list[np.ndarray], dict]:
    """Cut the table into n bands; prepend the page title + column header to each band.

    Header = rules at the top of the table up to the first big gap (the actif page has
    3 header rules, the passif page 2). Cuts are placed at the bottom edge of the grey
    TOTAL bars, so each band is one masse (immobilise / circulant / tresorerie) and
    always ends with its own total.
    """
    x, y, w, h = table_bbox(gray)
    rules = [r for r in horizontal_lines(gray) if y - 3 <= r <= y + h + 3]
    big_gap = 0.05 * h
    k = 0
    while k + 1 < len(rules) and rules[k + 1] - rules[k] < big_gap:
        k += 1
    header_end = rules[k] if rules else y + int(0.06 * h)
    top_block = gray[: header_end + 2, :]           # title, date, column titles
    body = [r for r in rules if r > header_end]
    bar_bottoms, i = [], 0                          # grey bars = pairs of close rules
    while i + 1 < len(body):
        if body[i + 1] - body[i] < 0.03 * h:
            bar_bottoms.append(body[i + 1])
            i += 2
        else:
            i += 1
    body_start, body_end = header_end, y + h
    cuts = bar_bottoms[: n - 1]
    if len(cuts) < n - 1:  # no bars found (other layout): fall back to even cuts
        cuts = [int(body_start + (body_end - body_start) * j / n) for j in range(1, n)]
    bounds = [body_start] + cuts + [body_end + 2]
    strips = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        band = gray[a:b, :]
        strips.append(np.vstack([top_block, np.full((6, gray.shape[1]), 255, np.uint8), band]))
    return strips, {"table_bbox": [x, y, w, h], "header_end": header_end, "cuts": cuts}


# ----------------------------------------------------------------------------- degraded scan
def degrade(gray: np.ndarray, seed: int = 0) -> np.ndarray:
    """Simulate a poor office scan: slight rotation, blur, noise, low-quality JPEG."""
    rng = np.random.default_rng(seed)
    h, w = gray.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), 1.2, 1.0)
    out = cv2.warpAffine(gray, M, (w, h), borderValue=255)
    out = cv2.GaussianBlur(out, (3, 3), 0.9)
    out = np.clip(out.astype(np.float32) * 0.9 + 20 + rng.normal(0, 12, out.shape), 0, 255).astype(np.uint8)
    out = cv2.resize(out, (int(w * 0.75), int(h * 0.75)), interpolation=cv2.INTER_AREA)
    ok, enc = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 45])
    return cv2.imdecode(enc, cv2.IMREAD_GRAYSCALE)


# ----------------------------------------------------------------------------- main
def process(pdf_path, n_strips: int = 3) -> dict:
    doc = pymupdf.open(pdf_path)
    name = pdf_path.stem
    base = IMG_DIR / name
    for sub in ("masked", "clean", "strips", "degraded"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    report = {"pdf": pdf_path.name, "dpi": DPI, "pages": []}
    for page in doc:
        i = page.number + 1
        rgb, boxes = render_masked(page)
        cv2.imwrite(str(base / "masked" / f"page_{i:02d}.png"), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        gray, info = clean(rgb)
        cv2.imwrite(str(base / "clean" / f"page_{i:02d}.png"), gray)
        strips, sinfo = make_strips(gray, n_strips)
        for k, s in enumerate(strips, 1):
            cv2.imwrite(str(base / "strips" / f"page_{i:02d}_strip_{k}.png"), s)
        cv2.imwrite(str(base / "degraded" / f"page_{i:02d}.png"), degrade(gray, seed=i))
        report["pages"].append({"page": i, "size_px": [rgb.shape[1], rgb.shape[0]],
                                "masked_boxes_pt": boxes, "has_text_layer": bool(page.get_text().strip()),
                                **info, **sinfo, "n_strips": len(strips)})
    (base / "preprocess_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=str(PDF_DIR / "bilan_group_9.pdf"))
    ap.add_argument("--strips", type=int, default=3)
    a = ap.parse_args()
    from pathlib import Path
    print(json.dumps(process(Path(a.pdf), a.strips), indent=2))
