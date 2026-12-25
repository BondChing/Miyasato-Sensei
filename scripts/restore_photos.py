#!/usr/bin/env python3
"""
Archival Photo Restoration Pipeline
Miyazato Eiichi Memorial Website (宮里栄一先生三回忌追善記念誌, 2001)

Reproducible OpenCV + NumPy + Pillow restoration pipeline that:
  1. Applies verified per-page upright rotations to original 3072x4096 scans.
  2. Performs exact 4-corner perspective deskew/cropping with zero wooden floor,
     zero white page margins, zero book-gutter shadows, and zero printed captions.
  3. Removes chromatic green/magenta halftone moire completely from monochrome
     assets via luminance extraction, gentle NLM denoising, illumination leveling,
     silver-gelatin tonal curves, and restrained unsharp masking.
  4. Preserves authentic warm color for color plates, clothbound book cover,
     shikishi calligraphy paper, vermilion hanko seals, and wooden plaques.
  5. Generates 560px WebP thumbnails, pixel-aligned raw/restored comparison pairs,
     photo_manifest.json, and visual proof contact sheets.
"""

from __future__ import annotations

import glob
import json
import math
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Paths
SRC_DIR = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "eaccf9a6-e314-492f-8bbf-6927573e67a0/scratch/book_pages"
)
SCRATCH_ROOT = SRC_DIR.parent
REPO_ROOT = Path("/home/antigravity/BondChing/Miyasato-Sensei")
OUT_IMG_ROOT = REPO_ROOT / "public" / "images"
PROOFS_DIR = SCRATCH_ROOT / "restored_proofs"
MANIFEST_PATH = SCRATCH_ROOT / "photo_manifest.json"

# Source page rotations (degrees CW: 0, 90, -90/270)
PAGE_ROTATIONS: Dict[str, int] = {
    "20": 90,
    "21": 90,
    "27": -90,
    "30": -90,
    "31": -90,
    "32": -90,
    "33": -90,
    "34": -90,
    "35": -90,
    "36": -90,
    "37": -90,
    "38": -90,
    "39": -90,
    "40": -90,
    "41": -90,
    "56": 90,   # verified upright at +90 CW (superseded by sharper #58)
    "58": 90,   # verified upright at +90 CW
}

Quad = List[Tuple[float, float]]  # TL, TR, BR, BL in normalized [0..1] upright coords

# Complete verified asset specification.
# Keys:
#   id, category, src_page, book_page, year, mode, quad, max_dim, quality,
#   make_thumb, is_color, note, params (optional overrides)
ASSETS: List[dict] = [
    # ------------------------------------------------------------------
    # 1. HERO & ARTIFACTS
    # ------------------------------------------------------------------
    {
        "id": "cover-front",
        "category": "hero",
        "src_page": "01",
        "book_page": "Cover",
        "year": 2001,
        "mode": "color_cover",
        "quad": [(0.203, 0.123), (0.875, 0.122), (0.992, 0.926), (0.070, 0.916)],
        "max_dim": 1800,
        "quality": 87,
        "make_thumb": True,
        "is_color": True,
        "note": "Perspective-deskewed clothbound linen cover (剛柔呑吐); wood desk removed, deep indigo cloth tone and silver-foil lettering preserved.",
    },
    {
        "id": "book-spines",
        "category": "artifacts",
        "src_page": "02",
        "book_page": "Spine",
        "year": 2001,
        "mode": "color_photo",
        "quad": [(0.004, 0.262), (0.996, 0.220), (0.996, 0.428), (0.004, 0.474)],
        "max_dim": 1800,
        "quality": 85,
        "make_thumb": True,
        "is_color": True,
        "note": "Perspective-leveled slipcase and hardcover clothbound spines side by side; desktop margin removed.",
        "params": {"wb_strength": 0.45, "clahe_mix": 0.12},
    },
    {
        "id": "miyazato-1972-portrait",
        "category": "hero",
        "src_page": "07",
        "book_page": "p.7 (Frontispiece)",
        "year": 1972,
        "mode": "color_photo",
        "quad": [(0.069, 0.136), (0.861, 0.159), (0.870, 0.838), (0.064, 0.840)],
        "max_dim": 1800,
        "quality": 87,
        "make_thumb": True,
        "is_color": True,
        "note": "Iconic 1972 color portrait beside the Jundokan signboard; perspective-deskewed, gentle white-balance and shadow recovery preserving authentic warmth.",
        "params": {"wb_strength": 0.30, "gamma_target": 0.48, "black_pct": 0.5, "white_pct": 99.6},
    },
    {
        "id": "jundokan-interior-front",
        "category": "artifacts",
        "src_page": "08",
        "book_page": "p.8 (Frontispiece)",
        "year": 2001,
        "mode": "color_photo",
        "quad": [(0.132, 0.090), (0.856, 0.091), (0.858, 0.456), (0.130, 0.457)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": True,
        "note": "Jundokan main shomen interior; deskewed, balanced neutral wall highlights while keeping warm Hinoki/wood tones.",
        "params": {"wb_strength": 0.35, "gamma_target": 0.49},
    },
    {
        "id": "jundokan-interior-full",
        "category": "artifacts",
        "src_page": "08",
        "book_page": "p.8 (Frontispiece)",
        "year": 2001,
        "mode": "color_photo",
        "quad": [(0.137, 0.535), (0.858, 0.533), (0.861, 0.894), (0.135, 0.896)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": True,
        "note": "Jundokan full training hall view; perspective-corrected with balanced window highlights and polished floor tones.",
        "params": {"wb_strength": 0.35, "gamma_target": 0.49},
    },
    {
        "id": "jundokan-exterior",
        "category": "artifacts",
        "src_page": "10",
        "book_page": "p.10 (Frontispiece)",
        "year": 2001,
        "mode": "color_photo",
        "quad": [(0.114, 0.040), (0.901, 0.041), (0.920, 0.922), (0.123, 0.925)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": True,
        "note": "Jundokan exterior building in Naha; perspective-corrected and color-balanced to restore crisp Okinawan daylight.",
        "params": {"wb_strength": 0.25, "gamma_target": 0.50},
    },
    {
        "id": "bushin-statue",
        "category": "artifacts",
        "src_page": "54",
        "book_page": "p.54 (Ch.2)",
        "year": None,
        "mode": "bw_statue",
        "quad": [(0.115, 0.095), (0.885, 0.095), (0.890, 0.895), (0.110, 0.895)],
        "max_dim": 1800,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "Severe green/magenta chromatic moire completely removed via weighted luminance conversion, halftone denoising, subtle page-ground leveling, and neutral bronze-plate silver-gray grading.",
        "params": {"nlm_h": 7.0, "unsharp_amount": 0.45},
    },
    {
        "id": "jundokan-signs-current",
        "category": "artifacts",
        "src_page": "57",
        "book_page": "p.57 (Ch.2)",
        "year": None,
        "mode": "bw_neutral",
        "quad": [(0.088, 0.122), (0.450, 0.122), (0.440, 0.838), (0.082, 0.840)],
        "max_dim": 1400,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "Green/magenta halftone moire fully eliminated; converted to crisp neutral monochrome with leveled exposure and carved lettering clarity.",
        "params": {"nlm_h": 6.0, "flatten_mix": 0.35, "black_pct": 0.8, "white_pct": 99.2, "unsharp_amount": 0.55},
    },
    {
        "id": "jundokan-sign-old",
        "category": "artifacts",
        "src_page": "57",
        "book_page": "p.57 (Ch.2)",
        "year": None,
        "mode": "bw_neutral",
        "quad": [(0.632, 0.288), (0.893, 0.285), (0.896, 0.838), (0.634, 0.840)],
        "max_dim": 1400,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "Original OGKK wooden signboard; severe chromatic moire completely stripped to crisp neutral silver-gray tone.",
        "params": {"nlm_h": 6.0, "flatten_mix": 0.35, "black_pct": 0.8, "white_pct": 99.2, "unsharp_amount": 0.55},
    },
    {
        "id": "lineage-scan-p60",
        "category": "artifacts",
        "src_page": "60",
        "book_page": "p.60 (Ch.2)",
        "year": 2001,
        "mode": "bw_doc",
        "quad": [(0.052, 0.012), (0.952, 0.012), (0.955, 0.942), (0.052, 0.942)],
        "max_dim": 1800,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "Full-page archival scan of the 2001 OGKK Lineage Chart; illumination-leveled and sharpened for clear Japanese kanji inspection.",
        "params": {"flatten_mix": 0.82, "black_pct": 0.4, "white_pct": 97.2, "unsharp_amount": 0.6},
    },
    {
        "id": "org-chart-p61",
        "category": "artifacts",
        "src_page": "61",
        "book_page": "p.61 (Ch.2)",
        "year": 2001,
        "mode": "bw_doc",
        "quad": [(0.030, 0.042), (0.918, 0.044), (0.922, 0.940), (0.030, 0.942)],
        "max_dim": 1800,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "2001 OGKK Organization Chart (page 1: Advisors & Councillors); moire removed, background paper flattened, portraits and names crisply balanced.",
        "params": {"flatten_mix": 0.58, "nlm_h": 4.5, "black_pct": 0.6, "white_pct": 97.2, "unsharp_amount": 0.48},
    },
    {
        "id": "org-chart-p62",
        "category": "artifacts",
        "src_page": "62",
        "book_page": "p.62 (Ch.2)",
        "year": 2001,
        "mode": "bw_doc",
        "quad": [(0.106, 0.018), (0.958, 0.018), (0.968, 0.984), (0.108, 0.984)],
        "max_dim": 1800,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "2001 OGKK Organization Chart (page 2: Officers & Standing Directors); chromatic moire on portrait faces eliminated, lighting flattened cleanly.",
        "params": {"flatten_mix": 0.55, "nlm_h": 5.5, "black_pct": 0.7, "white_pct": 97.8, "unsharp_amount": 0.48},
    },

    # ------------------------------------------------------------------
    # 2. CALLIGRAPHY & PLAQUES
    # ------------------------------------------------------------------
    {
        "id": "ho-goju-donto",
        "category": "calligraphy",
        "src_page": "04",
        "book_page": "p.4 (Frontispiece)",
        "year": 1993,
        "mode": "color_calligraphy",
        "quad": [(0.224, 0.362), (0.733, 0.347), (0.766, 0.764), (0.226, 0.788)],
        "max_dim": 1800,
        "quality": 88,
        "make_thumb": True,
        "is_color": True,
        "note": "Strong perspective angle corrected to flat square shikishi format; authentic aged cream paper flecks, deep sumi brushwork, and vermilion hanko seal preserved.",
        "params": {"flatten_mix": 0.55, "ink_gamma": 1.08, "seal_boost": 1.28},
    },
    {
        "id": "kenkyo",
        "category": "calligraphy",
        "src_page": "05",
        "book_page": "p.5 (Frontispiece)",
        "year": 1993,
        "mode": "color_calligraphy",
        "quad": [(0.072, 0.112), (0.890, 0.097), (0.892, 0.766), (0.078, 0.776)],
        "max_dim": 1800,
        "quality": 88,
        "make_thumb": True,
        "is_color": True,
        "note": "Deskewed shikishi board; lower-right specular light glare smoothly leveled while preserving cream paper warmth, ink texture, and vermilion hanko seal.",
        "params": {"flatten_mix": 0.68, "ink_gamma": 1.08, "seal_boost": 1.28},
    },
    {
        "id": "kyudo-mugen",
        "category": "calligraphy",
        "src_page": "06",
        "book_page": "p.6 (Frontispiece)",
        "year": 1993,
        "mode": "color_calligraphy",
        "quad": [(0.180, 0.214), (0.898, 0.205), (0.900, 0.818), (0.184, 0.826)],
        "max_dim": 1800,
        "quality": 88,
        "make_thumb": True,
        "is_color": True,
        "note": "Deskewed shikishi board; subtle page-shadow gradient leveled while retaining natural cream flecked paper, expressive sumi strokes, and red seal.",
        "params": {"flatten_mix": 0.6, "ink_gamma": 1.08, "seal_boost": 1.28},
    },
    {
        "id": "plaque-shinshin-jizai",
        "category": "calligraphy",
        "src_page": "09",
        "book_page": "p.9 (Frontispiece)",
        "year": None,
        "mode": "color_plaque",
        "quad": [(0.174, 0.118), (0.922, 0.115), (0.920, 0.283), (0.174, 0.288)],
        "max_dim": 1600,
        "quality": 87,
        "make_thumb": True,
        "is_color": True,
        "note": "Wooden dojo plaque (心身自在); wall border trimmed, authentic aged wood frame patina and crisp calligraphy preserved.",
        "params": {"unsharp_amount": 0.55},
    },
    {
        "id": "plaque-kyudo-mugen",
        "category": "calligraphy",
        "src_page": "09",
        "book_page": "p.9 (Frontispiece)",
        "year": None,
        "mode": "color_plaque",
        "quad": [(0.164, 0.606), (0.906, 0.603), (0.906, 0.774), (0.165, 0.777)],
        "max_dim": 1600,
        "quality": 87,
        "make_thumb": True,
        "is_color": True,
        "note": "Wooden dojo plaque (究道無限); precisely deskewed with aged parchment warmth and brush inscription sharpened.",
        "params": {"unsharp_amount": 0.55},
    },
    {
        "id": "dojo-kun",
        "category": "calligraphy",
        "src_page": "59",
        "book_page": "p.59 (Ch.2)",
        "year": None,
        "mode": "bw_neutral",
        "quad": [(0.110, 0.136), (0.858, 0.118), (0.856, 0.361), (0.108, 0.386)],
        "max_dim": 1600,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "Dojo Kun calligraphy panel; perspective-deskewed, page shadows leveled, restored to clean neutral silver-gray tone for high readability.",
        "params": {"flatten_mix": 0.78, "nlm_h": 4.0, "black_pct": 0.6, "white_pct": 96.5, "unsharp_amount": 0.62},
    },
    {
        "id": "kata-names",
        "category": "calligraphy",
        "src_page": "59",
        "book_page": "p.59 (Ch.2)",
        "year": None,
        "mode": "bw_neutral",
        "quad": [(0.090, 0.590), (0.860, 0.578), (0.862, 0.798), (0.090, 0.816)],
        "max_dim": 1600,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "Traditional Kata roster panel; perspective-deskewed, background evenly leveled, neutral archival ink sharpening.",
        "params": {"flatten_mix": 0.78, "nlm_h": 4.0, "black_pct": 0.6, "white_pct": 96.5, "unsharp_amount": 0.62},
    },

    # ------------------------------------------------------------------
    # 3. CERTIFICATES & AWARDS (8 items from #27-#30)
    # ------------------------------------------------------------------
    {
        "id": "cert-1979-jkf-hanshi",
        "category": "certificates",
        "src_page": "27",
        "book_page": "p.27 (Ch.1)",
        "year": 1979,
        "mode": "certificate",
        "quad": [(0.072, 0.062), (0.836, 0.074), (0.834, 0.408), (0.068, 0.412)],
        "max_dim": 1600,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "JKF Gojukai Hanshi certificate (1979-09-08); perspective-flattened, green/magenta scanner cast stripped, gentle parchment leveling for crisp text and seal legibility.",
    },
    {
        "id": "cert-1988-ogkk-hanshi-10dan",
        "category": "certificates",
        "src_page": "27",
        "book_page": "p.27 (Ch.1)",
        "year": 1988,
        "mode": "certificate",
        "quad": [(0.148, 0.506), (0.840, 0.514), (0.848, 0.878), (0.148, 0.882)],
        "max_dim": 1600,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "OGKK Hanshi 10th Dan certificate (certificate reads Showa 63 / 1988-03-20; book caption misprints 1998); flattened and restored to crisp parchment grayscale.",
    },
    {
        "id": "cert-1999-kodokan-8dan",
        "category": "certificates",
        "src_page": "28",
        "book_page": "p.28 (Ch.1)",
        "year": 1999,
        "mode": "certificate",
        "quad": [(0.104, 0.044), (0.878, 0.036), (0.878, 0.354), (0.104, 0.364)],
        "max_dim": 1600,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "Kodokan Judo 8th Dan certificate (1999-12-10); perspective-corrected, neutral parchment illumination leveling preserving calligraphic strokes and seal.",
    },
    {
        "id": "cert-1993-jkf-commendation",
        "category": "certificates",
        "src_page": "28",
        "book_page": "p.28 (Ch.1)",
        "year": 1993,
        "mode": "certificate",
        "quad": [(0.112, 0.494), (0.870, 0.486), (0.876, 0.868), (0.114, 0.874)],
        "max_dim": 1600,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "JKF commendation certificate (1993-03-05); moire removed, ornamental border and vertical text sharpened in clean parchment grayscale.",
    },
    {
        "id": "cert-1994-budo-meritorious",
        "category": "certificates",
        "src_page": "29",
        "book_page": "p.29 (Ch.1)",
        "year": 1994,
        "mode": "certificate",
        "quad": [(0.158, 0.092), (0.866, 0.094), (0.870, 0.408), (0.156, 0.410)],
        "max_dim": 1600,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "Japanese Budo Meritorious Award certificate (1994-01-15); gutter shadow leveled, chromatic noise stripped, floral frame and text crisp.",
    },
    {
        "id": "cert-1995-okinawa-sports",
        "category": "certificates",
        "src_page": "29",
        "book_page": "p.29 (Ch.1)",
        "year": 1995,
        "mode": "certificate",
        "quad": [(0.140, 0.512), (0.896, 0.516), (0.892, 0.898), (0.138, 0.902)],
        "max_dim": 1600,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "Okinawa Prefectural Sports Meritorious Award (1995-01-20); perspective-flattened and restored to balanced neutral parchment monochrome.",
    },
    {
        "id": "cert-1998-monbu-minister",
        "category": "certificates",
        "src_page": "30",
        "book_page": "p.30 (Ch.1)",
        "year": 1998,
        "mode": "certificate",
        "quad": [(0.158, 0.120), (0.808, 0.096), (0.814, 0.408), (0.152, 0.406)],
        "max_dim": 1600,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "Minister of Education Physical Education Meritorious Award (1998-10-10); keystone perspective straightened, border and official seal clarified.",
    },
    {
        "id": "cert-1996-naha-municipal",
        "category": "certificates",
        "src_page": "30",
        "book_page": "p.30 (Ch.1)",
        "year": 1996,
        "mode": "certificate",
        "quad": [(0.102, 0.556), (0.822, 0.564), (0.820, 0.878), (0.098, 0.876)],
        "max_dim": 1600,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "Naha City Municipal Meritorious Award (1996-05-20); perspective-flattened with clean monochrome contrast highlighting the ornate wave-and-crest frame.",
    },

    # ------------------------------------------------------------------
    # 4. HISTORICAL PHOTO ARCHIVE (43 photos)
    # ------------------------------------------------------------------
    {
        "id": "ch2-1949-01-kumite-miyagi",
        "category": "archive",
        "src_page": "55",
        "book_page": "p.55 (Ch.2)",
        "year": 1949,
        "mode": "bw_vintage",
        "quad": [(0.083, 0.072), (0.845, 0.047), (0.854, 0.883), (0.106, 0.886)],
        "max_dim": 1800,
        "quality": 87,
        "make_thumb": True,
        "is_color": False,
        "note": "Flagship 1949 kumite photograph with Master Chojun Miyagi; tilted scan deskewed, rich silver-gelatin tonal curve and delicate warm tint applied while preserving original grain and expressions.",
        "params": {"nlm_h": 3.5, "black_pct": 0.9, "white_pct": 99.85, "white_out": 230.0, "black_out": 12.0, "gamma_target": 0.49, "scurve": 0.14, "clahe_mix": 0.16, "unsharp_amount": 0.46},
    },
    {
        "id": "ch2-1955-01-miyagi-memorial-group",
        "category": "archive",
        "src_page": "58",
        "book_page": "p.56/58 (Ch.2)",
        "year": 1955,
        "mode": "bw_vintage",
        # #58 rotated +90 CW (180 flip of g13 -90 CCW coords); refined right after proof!
        "quad": [(0.004, 0.106), (0.985, 0.118), (0.982, 0.888), (0.004, 0.896)],
        "max_dim": 2400,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "Deduplicated from #56/#58: #58 selected for measurably sharper facial detail after stripping heavy chromatic moire; rotated +90 CW, high-res 2400px master for face-by-face inspection.",
        "params": {"nlm_h": 5.5, "black_pct": 0.7, "white_pct": 99.2, "gamma_target": 0.48, "clahe_mix": 0.18, "unsharp_amount": 0.50},
    },
    {
        "id": "train-1978-01-seyunchin",
        "category": "archive",
        "src_page": "31",
        "book_page": "p.31 (Ch.1)",
        "year": 1978,
        "mode": "bw_vintage",
        "quad": [(0.468, 0.068), (0.864, 0.088), (0.866, 0.431), (0.472, 0.431)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1978 Seyunchin demonstration; page tilt corrected, neutral silver-gelatin contrast balanced.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.12},
    },
    {
        "id": "train-1983-01-seisan-demo",
        "category": "archive",
        "src_page": "31",
        "book_page": "p.31 (Ch.1)",
        "year": 1983,
        "mode": "bw_vintage",
        "quad": [(0.089, 0.503), (0.894, 0.496), (0.897, 0.887), (0.083, 0.893)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "Severe green/magenta moire across gymnasium background completely stripped via luminance extraction and gentle halftone smoothing; haze lifted gently.",
        "params": {"nlm_h": 6.0, "black_pct": 0.8, "white_pct": 99.4, "clahe_mix": 0.25, "gamma_target": 0.46},
    },
    {
        "id": "train-1954-01-saifa",
        "category": "archive",
        "src_page": "32",
        "book_page": "p.32 (Ch.1)",
        "year": 1954,
        "mode": "bw_vintage",
        "quad": [(0.150, 0.046), (0.484, 0.032), (0.482, 0.394), (0.141, 0.406)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1954 Saifa training photo; tilted edge deskewed, shadow separation and crisp silver-gelatin highlights restored.",
        "params": {"nlm_h": 4.2, "black_pct": 0.9, "white_pct": 99.85, "white_out": 232.0, "black_out": 12.0, "gamma_target": 0.49, "scurve": 0.14, "clahe_mix": 0.18, "unsharp_amount": 0.46},
    },
    {
        "id": "train-1960-01-tensho",
        "category": "archive",
        "src_page": "32",
        "book_page": "p.32 (Ch.1)",
        "year": 1960,
        "mode": "bw_vintage",
        "quad": [(0.544, 0.022), (0.894, 0.016), (0.897, 0.403), (0.549, 0.396)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1960 Tensho practice at Ryukyu Police Academy dojo; perspective-corrected with deep natural contrast.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.16},
    },
    {
        "id": "train-1960-02-kongoken",
        "category": "archive",
        "src_page": "32",
        "book_page": "p.32 (Ch.1)",
        "year": 1960,
        "mode": "bw_vintage",
        "quad": [(0.305, 0.468), (0.734, 0.463), (0.731, 0.874), (0.296, 0.880)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1960 Kongoken conditioning; haze reduced and tonal depth balanced without losing foliage or iron ring detail.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.22, "gamma_target": 0.45},
    },
    {
        "id": "train-1950-01-judo-tournament",
        "category": "archive",
        "src_page": "33",
        "book_page": "p.33 (Ch.1)",
        "year": 1950,
        "mode": "bw_vintage",
        "quad": [(0.119, 0.068), (0.860, 0.044), (0.858, 0.427), (0.116, 0.447)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1950 inter-district Judo tournament; perspective-straightened, moire eliminated, tournament banner calligraphy clarified.",
        "params": {"nlm_h": 5.0, "clahe_mix": 0.16},
    },
    {
        "id": "train-1960-03-judo-training",
        "category": "archive",
        "src_page": "33",
        "book_page": "p.33 (Ch.1)",
        "year": 1960,
        "mode": "bw_vintage",
        "quad": [(0.285, 0.513), (0.728, 0.512), (0.730, 0.914), (0.283, 0.920)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1960 Judo throw; severe chromatic moire completely eliminated, crisp monochrome dynamic range restored.",
        "params": {"nlm_h": 5.8, "clahe_mix": 0.16},
    },
    {
        "id": "family-1994-01-wife-kikuchi-award",
        "category": "archive",
        "src_page": "34",
        "book_page": "p.34 (Ch.1)",
        "year": 1994,
        "mode": "bw_vintage",
        "quad": [(0.070, 0.062), (0.500, 0.057), (0.494, 0.576), (0.054, 0.583)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1994 Budo Meritorious Award celebration with wife Kikuko; deskewed, flat midtone veil lifted for warm clear portraits.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.18, "gamma_target": 0.45},
    },
    {
        "id": "family-1966-01-old-dojo-garden",
        "category": "archive",
        "src_page": "34",
        "book_page": "p.34 (Ch.1)",
        "year": 1966,
        "mode": "bw_vintage",
        "quad": [(0.515, 0.516), (0.820, 0.519), (0.820, 0.870), (0.513, 0.868)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1966 family portrait in the old Jundokan garden; balanced facial highlights and crisp silver-gelatin blacks.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.14},
    },
    {
        "id": "work-1971-01-police-academy",
        "category": "archive",
        "src_page": "35",
        "book_page": "p.35 (Ch.1)",
        "year": 1971,
        "mode": "bw_vintage",
        "quad": [(0.086, 0.244), (0.910, 0.239), (0.914, 0.623), (0.081, 0.638)],
        "max_dim": 2400,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "1971 Okinawa Police Academy group photo (age 48); severe green/magenta moire across uniforms completely removed, exported at 2400px wide for inspecting individual officers.",
        "params": {"nlm_h": 8.5, "pre_blur": 0.55, "clahe_mix": 0.16, "gamma_target": 0.46, "unsharp_amount": 0.45},
    },
    {
        "id": "karate-1997-02-18th-ogkk-miyazato-speech",
        "category": "archive",
        "src_page": "36",
        "book_page": "p.36 (Ch.1)",
        "year": 1997,
        "mode": "bw_vintage",
        "quad": [(0.186, 0.096), (0.528, 0.088), (0.526, 0.434), (0.178, 0.442)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1997 18th OGKK Championships speech; left book-curve skew straightened and tonal contrast balanced.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.14},
    },
    {
        "id": "karate-1997-03-18th-ogkk-muramatu-speech",
        "category": "archive",
        "src_page": "36",
        "book_page": "p.36 (Ch.1)",
        "year": 1997,
        "mode": "bw_vintage",
        "quad": [(0.585, 0.166), (0.862, 0.162), (0.864, 0.436), (0.585, 0.439)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1997 18th OGKK Championships speech by Muramatu Masataka; clean monochrome restoration.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.14},
    },
    {
        "id": "karate-1997-01-18th-ogkk-panel",
        "category": "archive",
        "src_page": "36",
        "book_page": "p.36 (Ch.1)",
        "year": 1997,
        "mode": "bw_vintage",
        "quad": [(0.153, 0.501), (0.888, 0.490), (0.893, 0.870), (0.146, 0.876)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1997 18th OGKK Championships officials on stage; perspective-corrected with balanced suit/background contrast.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.16},
    },
    {
        "id": "karate-1996-01-17th-ogkk-panel",
        "category": "archive",
        "src_page": "37",
        "book_page": "p.37 (Ch.1)",
        "year": 1996,
        "mode": "bw_vintage",
        "quad": [(0.143, 0.068), (0.883, 0.063), (0.888, 0.266), (0.143, 0.276)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1996 17th OGKK Championships head table; deskewed and banner lettering sharpened.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.16},
    },
    {
        "id": "karate-1996-02-naha-award-friends",
        "category": "archive",
        "src_page": "37",
        "book_page": "p.37 (Ch.1)",
        "year": 1996,
        "mode": "bw_vintage",
        "quad": [(0.142, 0.334), (0.892, 0.328), (0.900, 0.544), (0.138, 0.552)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1996 Naha Municipal Award celebration with lifelong friends Tokeshi shinei and Kinjyo Tousei; clean silver-gelatin portrait toning.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.16},
    },
    {
        "id": "karate-1988-01-35th-officials",
        "category": "archive",
        "src_page": "37",
        "book_page": "p.37 (Ch.1)",
        "year": 1988,
        "mode": "bw_vintage",
        "quad": [(0.135, 0.604), (0.906, 0.598), (0.908, 0.854), (0.131, 0.864)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1988 35th Anniversary tournament officials; perspective-deskewed, highlights lifted for clear shirts and signage.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.15},
    },
    {
        "id": "karate-1988-02-35th-championships-stage",
        "category": "archive",
        "src_page": "38",
        "book_page": "p.38 (Ch.1)",
        "year": 1988,
        "mode": "bw_vintage",
        "quad": [(0.166, 0.104), (0.844, 0.082), (0.854, 0.410), (0.160, 0.398)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1988 Jundokan 35th Anniversary Championships stage; page-curl skew rectified and banner text sharpened.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.16},
    },
    {
        "id": "karate-1988-03-35th-celebration-awards",
        "category": "archive",
        "src_page": "38",
        "book_page": "p.38 (Ch.1)",
        "year": 1988,
        "mode": "bw_vintage",
        "quad": [(0.137, 0.490), (0.864, 0.490), (0.874, 0.854), (0.124, 0.854)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1988 Jundokan 35th Anniversary award recipients; chromatic noise removed and balanced dark-suit shadow detail.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.16},
    },
    {
        "id": "karate-1988-04-35th-miyahira-tasaki",
        "category": "archive",
        "src_page": "39",
        "book_page": "p.39 (Ch.1)",
        "year": 1988,
        "mode": "bw_vintage",
        "quad": [(0.123, 0.091), (0.863, 0.083), (0.878, 0.433), (0.123, 0.446)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1988 35th Anniversary portrait with Katsuya Miyahira and Atsushi Tasaki; glare-haze reduced and contrast deepened.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.18, "gamma_target": 0.46},
    },
    {
        "id": "karate-1988-05-35th-ceremony",
        "category": "archive",
        "src_page": "39",
        "book_page": "p.39 (Ch.1)",
        "year": 1988,
        "mode": "bw_vintage",
        "quad": [(0.116, 0.503), (0.890, 0.496), (0.900, 0.900), (0.111, 0.903)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1988 35th Anniversary ceremony presentation; balanced dark banquet lighting with gentle highlight protection.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.18},
    },
    {
        "id": "karate-1988-06-35th-stage-wide",
        "category": "archive",
        "src_page": "40",
        "book_page": "p.40 (Ch.1)",
        "year": 1988,
        "mode": "bw_vintage",
        "quad": [(0.091, 0.094), (0.818, 0.088), (0.836, 0.450), (0.081, 0.434)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1988 35th Anniversary Championships wide stage view; perspective corrected and crisp overhead banner contrast restored.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.16},
    },
    {
        "id": "karate-1988-07-35th-hirata-tasaki",
        "category": "archive",
        "src_page": "40",
        "book_page": "p.40 (Ch.1)",
        "year": 1988,
        "mode": "bw_vintage",
        "quad": [(0.133, 0.516), (0.788, 0.509), (0.790, 0.856), (0.123, 0.856)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1988 35th Anniversary celebration with Seiei Hirata and Atsushi Tasaki; clean tonal grading and suit separation.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.14},
    },
    {
        "id": "karate-1987-01-kaiho-miyahira",
        "category": "archive",
        "src_page": "41",
        "book_page": "p.41 (Ch.1)",
        "year": 1987,
        "mode": "bw_vintage",
        "quad": [(0.119, 0.074), (0.876, 0.050), (0.883, 0.446), (0.119, 0.444)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1987 Kaiho National Sports Festival handshake with Katsuya Miyahira; slight tilt rectified, soft flash falloff leveled.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.15},
    },
    {
        "id": "karate-1987-02-kaiho-kokutai-officials",
        "category": "archive",
        "src_page": "41",
        "book_page": "p.41 (Ch.1)",
        "year": 1987,
        "mode": "bw_vintage",
        "quad": [(0.108, 0.531), (0.891, 0.521), (0.896, 0.918), (0.102, 0.928)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1987 42nd National Sports Festival officials; perspective-deskewed, emblem banner and faces balanced cleanly.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.16},
    },
    {
        "id": "karate-1980-01-1st-ogkk-championships",
        "category": "archive",
        "src_page": "42",
        "book_page": "p.42 (Ch.1)",
        "year": 1980,
        "mode": "bw_vintage",
        "quad": [(0.156, 0.030), (0.946, 0.024), (0.944, 0.396), (0.153, 0.395)],
        "max_dim": 2400,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "1980 1st All-Okinawa Goju-ryu Championships group portrait; high-resolution 2400px master preserving faces across all rows.",
        "params": {"nlm_h": 4.8, "black_pct": 0.9, "white_pct": 99.7, "gamma_target": 0.56, "scurve": 0.26, "clahe_mix": 0.22, "unsharp_amount": 0.52},
    },
    {
        "id": "karate-1976-01-eidokan-sanchin",
        "category": "archive",
        "src_page": "42",
        "book_page": "p.42 (Ch.1)",
        "year": 1976,
        "mode": "bw_vintage",
        "quad": [(0.339, 0.511), (0.796, 0.509), (0.798, 0.923), (0.343, 0.926)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1976 Sanchin instruction at Eidokan (Shizuoka); green/magenta shadow cast completely eliminated, warm monochrome depth restored.",
        "params": {"nlm_h": 5.2, "clahe_mix": 0.22, "gamma_target": 0.48},
    },
    {
        "id": "karate-1995-01-spain-jundokan",
        "category": "archive",
        "src_page": "43",
        "book_page": "p.43 (Ch.1)",
        "year": 1995,
        "mode": "bw_vintage",
        "quad": [(0.077, 0.089), (0.868, 0.070), (0.868, 0.460), (0.081, 0.470)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1995 Jundokan Spain visit; perspective-corrected, uniform whites and wooden dojo plaque balanced cleanly.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.14},
    },
    {
        "id": "karate-1976-02-onaga-spain",
        "category": "archive",
        "src_page": "43",
        "book_page": "p.43 (Ch.1)",
        "year": 1976,
        "mode": "bw_vintage",
        "quad": [(0.279, 0.543), (0.676, 0.539), (0.678, 0.940), (0.279, 0.943)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1976 portrait with Ryoichi Onaga; heavy green/magenta dark-wall moire completely stripped, midtone faces brightened cleanly.",
        "params": {"nlm_h": 5.5, "clahe_mix": 0.22, "gamma_target": 0.47},
    },
    {
        "id": "karate-1970-01-new-dojo-completion",
        "category": "archive",
        "src_page": "44",
        "book_page": "p.44 (Ch.1)",
        "year": 1970,
        "mode": "bw_vintage",
        "quad": [(0.126, 0.047), (0.890, 0.044), (0.893, 0.443), (0.126, 0.446)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1970 completion celebration of the new Jundokan dojo; clean silver-gelatin tonal grading retaining overhead plaques.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.16, "flatten_mix": 0.25},
    },
    {
        "id": "karate-1967-01-all-okinawa-karate-fed",
        "category": "archive",
        "src_page": "44",
        "book_page": "p.44 (Ch.1)",
        "year": 1967,
        "mode": "bw_vintage",
        "quad": [(0.123, 0.521), (0.898, 0.519), (0.900, 0.913), (0.119, 0.913)],
        "max_dim": 2400,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "1967 All-Okinawa Karatedo Federation inauguration group photo; right gutter shadow eased softly, exported at 2400px wide for inspecting faces.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.20, "flatten_mix": 0.28, "unsharp_amount": 0.52},
    },
    {
        "id": "karate-1957-01-old-dojo-iha",
        "category": "archive",
        "src_page": "45",
        "book_page": "p.45 (Ch.1)",
        "year": 1957,
        "mode": "bw_vintage",
        "quad": [(0.113, 0.066), (0.896, 0.066), (0.898, 0.816), (0.113, 0.810)],
        "max_dim": 1600,
        "quality": 86,
        "make_thumb": True,
        "is_color": False,
        "note": "1957 portrait in the original Jundokan dojo beneath the Shinshin Jizai plaque with Kousin Iha; crisp wood grain and balanced dogi highlights.",
        "params": {"nlm_h": 4.0, "clahe_mix": 0.14},
    },
    {
        "id": "karate-nd-01-miyagi-bust-toguchi-yagi",
        "category": "archive",
        "src_page": "46",
        "book_page": "p.46 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.071, 0.054), (0.911, 0.052), (0.914, 0.427), (0.071, 0.430)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "Receiving the bronze bust of Master Chojun Miyagi with Seikichi Toguchi and Meitoku Yagi; glare lifted and portrait tones balanced.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.16, "gamma_target": 0.45},
    },
    {
        "id": "karate-nd-02-higa-kaneshima-arakaki",
        "category": "archive",
        "src_page": "46",
        "book_page": "p.46 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.063, 0.511), (0.890, 0.509), (0.890, 0.933), (0.061, 0.933)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "Five senior Goju-ryu masters gathered (book caption names four); subtle color tint stripped and rich silver-gelatin contrast restored.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.14},
    },
    {
        "id": "karate-1954-01-with-iha",
        "category": "archive",
        "src_page": "47",
        "book_page": "p.47 (Ch.1)",
        "year": 1954,
        "mode": "bw_vintage",
        "quad": [(0.196, 0.063), (0.766, 0.059), (0.760, 0.448), (0.199, 0.450)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1954 informal portrait with Kousin Iha; clean monochrome grain preservation and balanced skin/highlight tones.",
        "params": {"nlm_h": 4.0, "clahe_mix": 0.14},
    },
    {
        "id": "karate-1953-01-with-tamaki",
        "category": "archive",
        "src_page": "47",
        "book_page": "p.47 (Ch.1)",
        "year": 1953,
        "mode": "bw_vintage",
        "quad": [(0.199, 0.523), (0.766, 0.523), (0.766, 0.910), (0.199, 0.913)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "1953 portrait with Seigen Tamaki; refined shadow lift and classic silver-gelatin contrast.",
        "params": {"nlm_h": 4.0, "clahe_mix": 0.14},
    },
    {
        "id": "karate-1995-02-kinjyo-iha",
        "category": "archive",
        "src_page": "48",
        "book_page": "p.48 (Ch.1)",
        "year": 1995,
        "mode": "bw_vintage",
        "quad": [(0.139, 0.069), (0.856, 0.063), (0.856, 0.456), (0.136, 0.456)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1995 gathering with Kinjyo Tousei and Iha Kousin; neutral contrast recovery lifting midtone veil.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.16},
    },
    {
        "id": "karate-1990-01-kina-kinjyo",
        "category": "archive",
        "src_page": "48",
        "book_page": "p.48 (Ch.1)",
        "year": 1990,
        "mode": "bw_vintage",
        "quad": [(0.131, 0.569), (0.536, 0.569), (0.536, 0.893), (0.129, 0.896)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1990 gathering with Yoshinori Kina and Kinjyo Tousei; clean archival monochrome balancing.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.14},
    },
    {
        "id": "karate-1990-02-teruya-yaeyama",
        "category": "archive",
        "src_page": "48",
        "book_page": "p.48 (Ch.1)",
        "year": 1990,
        "mode": "bw_vintage",
        "quad": [(0.589, 0.526), (0.841, 0.523), (0.844, 0.893), (0.591, 0.893)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "1990 Yaeyama visit with Koei Teruya; balanced outdoor contrast and shadow detail.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.16},
    },
    {
        "id": "karate-1999-01-hokkaido-23rd",
        "category": "archive",
        "src_page": "49",
        "book_page": "p.49 (Ch.1)",
        "year": 1999,
        "mode": "bw_vintage",
        "quad": [(0.135, 0.072), (0.914, 0.044), (0.914, 0.444), (0.126, 0.448)],
        "max_dim": 1600,
        "quality": 84,
        "make_thumb": True,
        "is_color": False,
        "note": "June 1999 23rd Hokkaido Championships banquet in Kushiro; page tilt rectified and deep shadows cleanly balanced.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.16},
    },
    {
        "id": "karate-1987-03-taiwan-goodwill",
        "category": "archive",
        "src_page": "49",
        "book_page": "p.49 (Ch.1)",
        "year": 1987,
        "mode": "bw_vintage",
        "quad": [(0.121, 0.528), (0.918, 0.522), (0.921, 0.898), (0.121, 0.904)],
        "max_dim": 1600,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "December 1987 Jundokan goodwill trip in front of Chiang Kai-shek Memorial Hall, Taipei (book misprints '高尾'); sky and faces crisply separated.",
        "params": {"nlm_h": 4.2, "clahe_mix": 0.16},
    },
    {
        "id": "karate-nd-03-michael-mancuso-miyazato",
        "category": "archive",
        "src_page": "22",
        "book_page": "p.20 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.268, 0.742), (0.542, 0.745), (0.542, 0.922), (0.268, 0.922)],
        "max_dim": 1200,
        "quality": 85,
        "make_thumb": True,
        "is_color": False,
        "note": "Michael Mancuso with Sensei Eiichi Miyazato (from essay p.20); clean monochrome conversion removing paper yellow cast.",
        "params": {"nlm_h": 8.5, "pre_blur": 0.7, "bilateral": True, "clahe_mix": 0.04, "gamma_target": 0.49, "unsharp_amount": 0.3},
    },

    # ------------------------------------------------------------------
    # 5. PORTRAITS (11 Tribute Authors + 4 Champions)
    # ------------------------------------------------------------------
    {
        "id": "author-iha-kousin",
        "category": "portraits",
        "src_page": "15",
        "book_page": "p.13 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.114, 0.064), (0.270, 0.060), (0.271, 0.194), (0.115, 0.196)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Author portrait: Iha Kousin (伊波康進); cropped cleanly, moire stripped, silver-gelatin portrait toning.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.12},
    },
    {
        "id": "author-miyazato-yoshihiro",
        "category": "portraits",
        "src_page": "16",
        "book_page": "p.14 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.112, 0.054), (0.270, 0.046), (0.270, 0.184), (0.114, 0.188)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Author portrait: Miyazato Yoshihiro (宮里善博); cropped cleanly and restored to crisp archival monochrome.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.12},
    },
    {
        "id": "author-miyahira-katsuya",
        "category": "portraits",
        "src_page": "17",
        "book_page": "p.15 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.088, 0.104), (0.246, 0.098), (0.256, 0.270), (0.090, 0.270)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Author portrait: Miyahira Katsuya (宮平勝哉); clean archival monochrome portrait restoration.",
        "params": {"nlm_h": 7.5, "pre_blur": 0.55, "clahe_mix": 0.08, "unsharp_amount": 0.38},
    },
    {
        "id": "author-iraha-choketu",
        "category": "portraits",
        "src_page": "18",
        "book_page": "p.16 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.145, 0.086), (0.304, 0.086), (0.304, 0.214), (0.146, 0.214)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Author portrait: Iraha Choketu (伊良波長傑); clean archival monochrome portrait restoration.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.12},
    },
    {
        "id": "author-tokeshi-shinei",
        "category": "portraits",
        "src_page": "19",
        "book_page": "p.17 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.086, 0.072), (0.202, 0.072), (0.202, 0.184), (0.086, 0.184)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Author portrait: Tokeshi shinei (渡慶次真榮); separated cleanly from paired portrait beside Kinjyo Tousei.",
        "params": {"nlm_h": 6.0, "clahe_mix": 0.08},
    },
    {
        "id": "author-kinjyo-tousei",
        "category": "portraits",
        "src_page": "19",
        "book_page": "p.17 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.232, 0.072), (0.348, 0.072), (0.348, 0.184), (0.232, 0.184)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Author portrait: Kinjyo Tousei (金城棟正); separated cleanly from paired portrait beside Tokeshi shinei.",
        "params": {"nlm_h": 6.0, "clahe_mix": 0.08},
    },
    {
        "id": "author-muramatu-masataka",
        "category": "portraits",
        "src_page": "20",
        "book_page": "p.18 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.152, 0.088), (0.296, 0.082), (0.290, 0.198), (0.146, 0.205)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Author portrait: Muramatu Masataka (村松真孝); rotated +90 CW, clean monochrome restoration.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.12},
    },
    {
        "id": "author-onaga-ryoichi",
        "category": "portraits",
        "src_page": "21",
        "book_page": "p.19 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.146, 0.102), (0.302, 0.102), (0.304, 0.220), (0.146, 0.220)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Author portrait: Onaga Ryoichi (翁長良一); rotated +90 CW, clean monochrome restoration.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.12},
    },
    {
        "id": "author-michael-mancuso",
        "category": "portraits",
        "src_page": "22",
        "book_page": "p.20 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.153, 0.079), (0.286, 0.068), (0.271, 0.190), (0.137, 0.200)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Author portrait: Michael Mancuso; clean monochrome restoration.",
        "params": {"nlm_h": 6.5, "clahe_mix": 0.08},
    },
    {
        "id": "author-norimoto-kyo",
        "category": "portraits",
        "src_page": "23",
        "book_page": "p.21 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.095, 0.096), (0.246, 0.094), (0.248, 0.204), (0.096, 0.204)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Author portrait: Norimoto Kyo (則元京); clean monochrome restoration.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.12},
    },
    {
        "id": "author-yogi-yuusuke",
        "category": "portraits",
        "src_page": "24",
        "book_page": "p.22 (Ch.1)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.132, 0.124), (0.268, 0.118), (0.272, 0.234), (0.134, 0.240)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Author portrait: Yogi Yuusuke (與儀雄介); clean monochrome restoration.",
        "params": {"nlm_h": 4.5, "clahe_mix": 0.12},
    },
    {
        "id": "champ-chinen-shinzo",
        "category": "portraits",
        "src_page": "63",
        "book_page": "p.63 (Ch.2)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.094, 0.178), (0.182, 0.178), (0.182, 0.267), (0.094, 0.267)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Champion portrait: Chinen Shinzo (知念真三); halftone smoothed and tone-balanced.",
        "params": {"nlm_h": 5.5, "white_pct": 97.5, "clahe_mix": 0.08},
    },
    {
        "id": "champ-kikukawa-masanari",
        "category": "portraits",
        "src_page": "63",
        "book_page": "p.63 (Ch.2)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.070, 0.505), (0.172, 0.505), (0.172, 0.602), (0.070, 0.602)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Champion portrait: Kikukawa Masanari (喜久川政成); halftone smoothed and tone-balanced.",
        "params": {"nlm_h": 5.5, "white_pct": 97.5, "clahe_mix": 0.08},
    },
    {
        "id": "champ-kakazu-fumio",
        "category": "portraits",
        "src_page": "64",
        "book_page": "p.64 (Ch.2)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.030, 0.135), (0.138, 0.135), (0.138, 0.244), (0.030, 0.244)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Champion portrait: Kakazu Fumio (嘉数文男); halftone smoothed and tone-balanced.",
        "params": {"nlm_h": 5.5, "white_pct": 97.5, "clahe_mix": 0.08},
    },
    {
        "id": "champ-yogi-jitsukatsu",
        "category": "portraits",
        "src_page": "64",
        "book_page": "p.64 (Ch.2)",
        "year": None,
        "mode": "bw_vintage",
        "quad": [(0.025, 0.362), (0.138, 0.362), (0.138, 0.476), (0.025, 0.476)],
        "max_dim": 640,
        "quality": 85,
        "make_thumb": False,
        "is_color": False,
        "note": "Champion portrait: Yogi Jitsukatsu (与儀実勝); halftone smoothed and tone-balanced.",
        "params": {"nlm_h": 5.5, "white_pct": 97.5, "clahe_mix": 0.08},
    },
]

# Raw-vs-restored showcase pairs (exact same crop dimensions!)
COMPARE_PAIRS = [
    ("ch2-1949-01-kumite-miyagi", "raw-1949-kumite"),
    ("train-1954-01-saifa", "raw-1954-saifa"),
    ("bushin-statue", "raw-bushin-statue"),
]


def discover_source_files() -> Dict[str, Path]:
    mapping: Dict[str, Path] = {}
    for p in sorted(SRC_DIR.glob("*.jpg")):
        mapping[p.name[:2]] = p
    if len(mapping) < 75:
        raise RuntimeError(f"Expected 75 source pages in {SRC_DIR}, found {len(mapping)}")
    return mapping


def load_upright(path: Path, page_id: str) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise RuntimeError(f"Failed to read {path}")
    rot = PAGE_ROTATIONS.get(page_id, 0)
    if rot == 90:
        img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    elif rot == -90:
        img = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
    elif rot == 180:
        img = cv2.rotate(img, cv2.ROTATE_180)
    return img


def warp_quad(img: np.ndarray, quad: Quad) -> np.ndarray:
    h, w = img.shape[:2]
    src = np.array([(x * w, y * h) for (x, y) in quad], dtype=np.float32)
    tl, tr, br, bl = src
    top_w = float(np.linalg.norm(tr - tl))
    bot_w = float(np.linalg.norm(br - bl))
    left_h = float(np.linalg.norm(bl - tl))
    right_h = float(np.linalg.norm(br - tr))
    dst_w = max(64, int(round((top_w + bot_w) * 0.5)))
    dst_h = max(64, int(round((left_h + right_h) * 0.5)))
    dst = np.array([[0, 0], [dst_w - 1, 0], [dst_w - 1, dst_h - 1], [0, dst_h - 1]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(
        img,
        M,
        (dst_w, dst_h),
        flags=cv2.INTER_LANCZOS4,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return warped


def resize_max(img: np.ndarray, max_dim: int) -> np.ndarray:
    h, w = img.shape[:2]
    long_side = max(h, w)
    if long_side <= max_dim:
        return img
    scale = max_dim / float(long_side)
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))
    return cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)


def unsharp_mask(img: np.ndarray, amount: float = 0.48, radius: float = 1.1) -> np.ndarray:
    if amount <= 0:
        return img
    blur = cv2.GaussianBlur(img, (0, 0), sigmaX=radius, sigmaY=radius)
    sharp = cv2.addWeighted(img, 1.0 + amount, blur, -amount, 0.0)
    return np.clip(sharp, 0, 255).astype(np.uint8)


def apply_scurve(arr_01: np.ndarray, strength: float = 0.20) -> np.ndarray:
    if strength <= 0:
        return arr_01
    # Smooth cubic S-curve around 0.5
    s = arr_01 * arr_01 * (3.0 - 2.0 * arr_01)
    return np.clip(arr_01 * (1.0 - strength) + s * strength, 0.0, 1.0)


def flatten_illumination(gray: np.ndarray, mix: float = 0.0, sigma_ratio: float = 0.09, target_bg: float = 242.0) -> np.ndarray:
    if mix <= 0:
        return gray
    h, w = gray.shape[:2]
    # Work at reduced resolution for huge speed & super smooth background estimate
    ds = max(1, int(max(h, w) / 480))
    small = cv2.resize(gray, (max(16, w // ds), max(16, h // ds)), interpolation=cv2.INTER_AREA).astype(np.float32)
    sigma = max(10.0, max(small.shape) * sigma_ratio)
    bg_small = cv2.GaussianBlur(small, (0, 0), sigmaX=sigma, sigmaY=sigma)
    bg = cv2.resize(bg_small, (w, h), interpolation=cv2.INTER_LINEAR)
    bg = np.maximum(bg, 45.0)
    # Divide gently toward bright median paper level so dark photos aren't blown out
    ref = float(np.percentile(bg, 85))
    div = np.clip(gray.astype(np.float32) * (ref / bg), 0, 255)
    out = gray.astype(np.float32) * (1.0 - mix) + div * mix
    return np.clip(out, 0, 255).astype(np.uint8)


def tone_silver_gelatin(gray: np.ndarray, black_out: float = 10.0, white_out: float = 244.0,
                        black_pct: float = 0.8, white_pct: float = 99.3,
                        gamma_target: Optional[float] = None,
                        scurve: float = 0.20,
                        clahe_mix: float = 0.0,
                        warmth: Tuple[float, float, float] = (3.0, 1.0, -2.0)) -> np.ndarray:
    g = gray.astype(np.float32)
    lo, hi = np.percentile(g, (black_pct, white_pct))
    hi = max(hi, lo + 20.0)
    n = np.clip((g - lo) / (hi - lo), 0.0, 1.0)

    if gamma_target is not None:
        med = float(np.median(n))
        med = max(0.18, min(0.82, med))
        gamma = math.log(gamma_target) / math.log(med)
        gamma = max(0.76, min(1.28, gamma))
        n = np.power(n, gamma)

    n = apply_scurve(n, scurve)
    toned = np.clip(black_out + n * (white_out - black_out), 0, 255).astype(np.uint8)

    if clahe_mix > 0:
        clahe = cv2.createCLAHE(clipLimit=1.25, tileGridSize=(8, 8))
        cl = clahe.apply(toned)
        toned = cv2.addWeighted(toned, 1.0 - clahe_mix, cl, clahe_mix, 0.0)

    # Convert to BGR with midtone-modulated archival warmth (or pure neutral if warmth == 0)
    if any(abs(v) > 0.01 for v in warmth):
        t01 = toned.astype(np.float32) / 255.0
        # Bell curve peaking in midtones so shadows & highlights stay dignified
        bell = np.sin(np.clip(t01, 0.0, 1.0) * math.pi)
        r = np.clip(toned.astype(np.float32) + warmth[0] * bell, 0, 255)
        gr = np.clip(toned.astype(np.float32) + warmth[1] * bell, 0, 255)
        b = np.clip(toned.astype(np.float32) + warmth[2] * bell, 0, 255)
        bgr = cv2.merge([b, gr, r]).astype(np.uint8)
    else:
        bgr = cv2.cvtColor(toned, cv2.COLOR_GRAY2BGR)
    return bgr


def to_weighted_luma(bgr: np.ndarray, weights=(0.30, 0.59, 0.11)) -> np.ndarray:
    b, g, r = cv2.split(bgr.astype(np.float32))
    wr, wg, wb = weights
    return np.clip(wr * r + wg * g + wb * b, 0, 255).astype(np.uint8)


def restore_bw_vintage(warped: np.ndarray, params: dict) -> np.ndarray:
    luma = to_weighted_luma(warped, (0.30, 0.59, 0.11))
    pre_blur = float(params.get("pre_blur", 0.0))
    if pre_blur > 0:
        luma = cv2.GaussianBlur(luma, (0, 0), sigmaX=pre_blur, sigmaY=pre_blur)
    nlm_h = float(params.get("nlm_h", 4.5))
    if nlm_h > 0:
        luma = cv2.fastNlMeansDenoising(luma, None, h=nlm_h, templateWindowSize=7, searchWindowSize=21)
    if params.get("bilateral"):
        luma = cv2.bilateralFilter(luma, d=5, sigmaColor=18, sigmaSpace=4.0)
    flat_mix = float(params.get("flatten_mix", 0.0))
    if flat_mix > 0:
        luma = flatten_illumination(luma, mix=flat_mix, sigma_ratio=0.14)
    bgr = tone_silver_gelatin(
        luma,
        black_out=float(params.get("black_out", 10.0)),
        white_out=float(params.get("white_out", 244.0)),
        black_pct=float(params.get("black_pct", 0.8)),
        white_pct=float(params.get("white_pct", 99.3)),
        gamma_target=params.get("gamma_target", None),
        scurve=float(params.get("scurve", 0.20)),
        clahe_mix=float(params.get("clahe_mix", 0.14)),
        warmth=(3.0, 1.0, -2.0),
    )
    bgr = unsharp_mask(bgr, amount=float(params.get("unsharp_amount", 0.48)), radius=float(params.get("unsharp_radius", 1.1)))
    return bgr


def restore_bw_statue(warped: np.ndarray, params: dict) -> np.ndarray:
    # Optimal channel mix suppresses the green/magenta moire while keeping bronze carving micro-contrast
    luma = to_weighted_luma(warped, (0.32, 0.58, 0.10))
    # Two-stage gentle halftone screen smoothing without waxing carved relief
    nlm_h = float(params.get("nlm_h", 7.0))
    luma = cv2.fastNlMeansDenoising(luma, None, h=nlm_h, templateWindowSize=7, searchWindowSize=21)
    luma = cv2.bilateralFilter(luma, d=5, sigmaColor=16, sigmaSpace=3.5)

    # Gentle paper-ground illumination flattening (using bright background pixels)
    h, w = luma.shape[:2]
    ds = max(1, int(max(h, w) / 400))
    small = cv2.resize(luma, (w // ds, h // ds), interpolation=cv2.INTER_AREA).astype(np.float32)
    # Morphological close estimates smooth paper illumination ignoring statue darks
    k = max(15, int(max(small.shape) * 0.14) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    bg_s = cv2.morphologyEx(small, cv2.MORPH_CLOSE, kernel)
    bg_s = cv2.GaussianBlur(bg_s, (0, 0), sigmaX=max(8.0, k * 0.4))
    bg = cv2.resize(bg_s, (w, h), interpolation=cv2.INTER_LINEAR)
    bg = np.maximum(bg, 120.0)
    ref = float(np.percentile(bg, 90))
    luma_flat = np.clip(luma.astype(np.float32) * (ref / bg), 0, 255).astype(np.uint8)
    luma = cv2.addWeighted(luma, 0.40, luma_flat, 0.60, 0.0)

    # Push clean white paper smoothly to ~245 while keeping bronze highlights & deep carving shadows crisp
    g = luma.astype(np.float32)
    lo, hi = np.percentile(g, (0.5, 96.5))
    n = np.clip((g - lo) / max(hi - lo, 20.0), 0.0, 1.0)
    # Gentle lift on bright background above 0.90 toward pure gallery paper white
    n = apply_scurve(n, 0.16)
    toned = np.clip(14.0 + n * 233.0, 0, 255).astype(np.uint8)

    bgr = cv2.cvtColor(toned, cv2.COLOR_GRAY2BGR)
    bgr = unsharp_mask(bgr, amount=float(params.get("unsharp_amount", 0.45)), radius=1.2)
    return bgr


def restore_bw_neutral(warped: np.ndarray, params: dict) -> np.ndarray:
    luma = to_weighted_luma(warped, (0.30, 0.59, 0.11))
    nlm_h = float(params.get("nlm_h", 5.0))
    if nlm_h > 0:
        luma = cv2.fastNlMeansDenoising(luma, None, h=nlm_h, templateWindowSize=7, searchWindowSize=21)
    flat_mix = float(params.get("flatten_mix", 0.50))
    if flat_mix > 0:
        luma = flatten_illumination(luma, mix=flat_mix, sigma_ratio=0.11)
    bgr = tone_silver_gelatin(
        luma,
        black_out=float(params.get("black_out", 12.0)),
        white_out=float(params.get("white_out", 244.0)),
        black_pct=float(params.get("black_pct", 0.6)),
        white_pct=float(params.get("white_pct", 98.8)),
        scurve=float(params.get("scurve", 0.22)),
        clahe_mix=0.0,
        warmth=(0.0, 0.0, 0.0),
    )
    bgr = unsharp_mask(bgr, amount=float(params.get("unsharp_amount", 0.55)), radius=1.0)
    return bgr


def restore_bw_doc(warped: np.ndarray, params: dict) -> np.ndarray:
    luma = to_weighted_luma(warped, (0.30, 0.59, 0.11))
    nlm_h = float(params.get("nlm_h", 3.5))
    if nlm_h > 0:
        luma = cv2.fastNlMeansDenoising(luma, None, h=nlm_h, templateWindowSize=7, searchWindowSize=21)
    flat_mix = float(params.get("flatten_mix", 0.78))
    # Use morphological close + blur for document background so text/portraits don't create dark halos
    h, w = luma.shape[:2]
    ds = max(1, int(max(h, w) / 480))
    small = cv2.resize(luma, (w // ds, h // ds), interpolation=cv2.INTER_AREA).astype(np.float32)
    k = max(15, int(max(small.shape) * 0.08) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    bg_s = cv2.morphologyEx(small, cv2.MORPH_CLOSE, kernel)
    bg_s = cv2.GaussianBlur(bg_s, (0, 0), sigmaX=max(8.0, k * 0.45))
    bg = cv2.resize(bg_s, (w, h), interpolation=cv2.INTER_LINEAR)
    bg = np.maximum(bg, 60.0)
    div = np.clip(luma.astype(np.float32) * (246.0 / bg), 0, 255)
    luma = np.clip(luma.astype(np.float32) * (1.0 - flat_mix) + div * flat_mix, 0, 255).astype(np.uint8)

    bgr = tone_silver_gelatin(
        luma,
        black_out=14.0,
        white_out=248.0,
        black_pct=float(params.get("black_pct", 0.4)),
        white_pct=float(params.get("white_pct", 98.2)),
        scurve=0.18,
        clahe_mix=0.0,
        warmth=(0.0, 0.0, 0.0),
    )
    bgr = unsharp_mask(bgr, amount=float(params.get("unsharp_amount", 0.52)), radius=1.0)
    return bgr


def restore_certificate(warped: np.ndarray, params: dict) -> np.ndarray:
    luma = to_weighted_luma(warped, (0.30, 0.59, 0.11))
    luma = cv2.fastNlMeansDenoising(luma, None, h=5.0, templateWindowSize=7, searchWindowSize=21)

    # Morphological close + blur estimates true paper illumination ignoring borders, calligraphy & seals
    h, w = luma.shape[:2]
    ds = max(1, int(max(h, w) / 480))
    small = cv2.resize(luma, (w // ds, h // ds), interpolation=cv2.INTER_AREA).astype(np.float32)
    k = max(17, int(max(small.shape) * 0.11) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    bg_s = cv2.morphologyEx(small, cv2.MORPH_CLOSE, kernel)
    bg_s = cv2.GaussianBlur(bg_s, (0, 0), sigmaX=max(12.0, k * 0.5))
    bg = cv2.resize(bg_s, (w, h), interpolation=cv2.INTER_LINEAR)
    bg = np.maximum(bg, 70.0)
    div = np.clip(luma.astype(np.float32) * (242.0 / bg), 0, 255)
    luma = np.clip(luma.astype(np.float32) * 0.14 + div * 0.86, 0, 255).astype(np.uint8)

    # Crisp warm parchment grayscale (subtle dignified paper warmth, zero green/magenta cast!)
    bgr = tone_silver_gelatin(
        luma,
        black_out=14.0,
        white_out=246.0,
        black_pct=0.6,
        white_pct=96.5,
        scurve=0.20,
        clahe_mix=0.06,
        warmth=(2.0, 1.0, -1.2),
    )
    bgr = unsharp_mask(bgr, amount=0.58, radius=1.0)
    return bgr


def limited_gray_world(bgr: np.ndarray, strength: float = 0.30) -> np.ndarray:
    if strength <= 0:
        return bgr
    arr = bgr.astype(np.float32)
    # Exclude deepest blacks & blown highlights from illuminant estimation
    luma = 0.114 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.299 * arr[:, :, 2]
    mask = (luma > 35) & (luma < 230)
    if np.count_nonzero(mask) < 200:
        return bgr
    means = np.array([arr[:, :, c][mask].mean() for c in range(3)], dtype=np.float32)
    avg = means.mean()
    gains = np.clip(avg / np.maximum(means, 1.0), 0.88, 1.14)
    gains = 1.0 + (gains - 1.0) * strength
    out = np.clip(arr * gains.reshape(1, 1, 3), 0, 255).astype(np.uint8)
    return out


def restore_color_photo(warped: np.ndarray, params: dict) -> np.ndarray:
    img = cv2.fastNlMeansDenoisingColored(warped, None, h=2.0, hColor=6.0, templateWindowSize=7, searchWindowSize=21)
    img = limited_gray_world(img, strength=float(params.get("wb_strength", 0.30)))

    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[:, :, 0]
    black_pct = float(params.get("black_pct", 0.6))
    white_pct = float(params.get("white_pct", 99.4))
    lo, hi = np.percentile(L, (black_pct, white_pct))
    n = np.clip((L - lo) / max(hi - lo, 20.0), 0.0, 1.0)
    if params.get("gamma_target") is not None:
        med = max(0.20, min(0.80, float(np.median(n))))
        gamma = max(0.82, min(1.18, math.log(float(params["gamma_target"])) / math.log(med)))
        n = np.power(n, gamma)
    n = apply_scurve(n, 0.14)
    L_out = 6.0 + n * 244.0
    clahe_mix = float(params.get("clahe_mix", 0.0))
    if clahe_mix > 0:
        clahe = cv2.createCLAHE(clipLimit=1.2, tileGridSize=(8, 8))
        L_cl = clahe.apply(np.clip(L_out, 0, 255).astype(np.uint8)).astype(np.float32)
        L_out = L_out * (1.0 - clahe_mix) + L_cl * clahe_mix
    lab[:, :, 0] = np.clip(L_out, 0, 255)
    # Very gentle vibrance bump (+5%)
    lab[:, :, 1] = np.clip((lab[:, :, 1] - 128.0) * 1.05 + 128.0, 0, 255)
    lab[:, :, 2] = np.clip((lab[:, :, 2] - 128.0) * 1.05 + 128.0, 0, 255)
    out = cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2BGR)
    out = unsharp_mask(out, amount=0.42, radius=1.1)
    return out


def restore_color_cover(warped: np.ndarray, params: dict) -> np.ndarray:
    img = cv2.fastNlMeansDenoisingColored(warped, None, h=2.5, hColor=7.0, templateWindowSize=7, searchWindowSize=21)
    # Gentle illumination leveling on the dark cloth cover so studio overhead light falloff evens gracefully
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[:, :, 0]
    h, w = L.shape
    ds = max(1, int(max(h, w) / 400))
    small = cv2.resize(L, (w // ds, h // ds), interpolation=cv2.INTER_AREA)
    # Exclude bright silver lettering before estimating cloth illumination
    p75 = np.percentile(small, 75)
    cloth_mask = small < (p75 + 25)
    cloth_fill = small.copy()
    cloth_fill[~cloth_mask] = np.median(small[cloth_mask])
    bg = cv2.GaussianBlur(cloth_fill, (0, 0), sigmaX=max(20.0, max(small.shape) * 0.22))
    bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_LINEAR)
    bg = np.maximum(bg, 15.0)
    ref = float(np.median(bg))
    L_flat = np.clip(L * (ref / bg), 0, 255)
    L = L * 0.45 + L_flat * 0.55

    # Anchor deep rich clothbound indigo without crushing woven linen texture
    lo, hi = np.percentile(L, (0.5, 99.7))
    n = np.clip((L - lo) / max(hi - lo, 25.0), 0.0, 1.0)
    n = apply_scurve(n, 0.16)
    lab[:, :, 0] = np.clip(10.0 + n * 238.0, 0, 255)
    lab[:, :, 1] = np.clip((lab[:, :, 1] - 128.0) * 1.08 + 128.0, 0, 255)
    lab[:, :, 2] = np.clip((lab[:, :, 2] - 128.0) * 1.08 + 128.0, 0, 255)
    out = cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2BGR)
    out = unsharp_mask(out, amount=0.45, radius=1.0)
    return out


def restore_color_calligraphy(warped: np.ndarray, params: dict) -> np.ndarray:
    img = cv2.fastNlMeansDenoisingColored(warped, None, h=2.0, hColor=6.5, templateWindowSize=7, searchWindowSize=21)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[:, :, 0]
    a = lab[:, :, 1]
    b = lab[:, :, 2]

    # Estimate cream shikishi paper illumination (morphological close ignores dark sumi ink & red seal!)
    h, w = L.shape
    ds = max(1, int(max(h, w) / 420))
    small = cv2.resize(L, (w // ds, h // ds), interpolation=cv2.INTER_AREA)
    k = max(17, int(max(small.shape) * 0.10) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    bg_s = cv2.morphologyEx(small, cv2.MORPH_CLOSE, kernel)
    bg_s = cv2.GaussianBlur(bg_s, (0, 0), sigmaX=max(12.0, k * 0.55))
    bg = cv2.resize(bg_s, (w, h), interpolation=cv2.INTER_LINEAR)
    bg = np.maximum(bg, 80.0)
    target_paper = float(np.percentile(bg, 75))
    L_flat = np.clip(L * (target_paper / bg), 0, 255)
    mix = float(params.get("flatten_mix", 0.58))
    L = L * (1.0 - mix) + L_flat * mix

    # Clean cream paper bright point & deepen sumi ink while keeping authentic paper grain
    lo, hi = np.percentile(L, (0.2, 92.0))
    n = np.clip((L - lo) / max(hi - lo, 25.0), 0.0, 1.0)
    ink_gamma = float(params.get("ink_gamma", 1.10))
    # Darken mid-low ink strokes gently while lifting cream paper to luminous museum shikishi tone
    n = np.power(n, ink_gamma)
    L_out = 10.0 + n * 230.0
    lab[:, :, 0] = np.clip(L_out, 0, 255)

    # Preserve authentic shikishi cream warmth & gently enrich the vermilion hanko seal!
    seal_mask = np.clip((a - 134.0) / 14.0, 0.0, 1.0)
    seal_boost = float(params.get("seal_boost", 1.15))
    lab[:, :, 1] = np.clip(128.0 + (a - 128.0) * (1.04 + (seal_boost - 1.0) * seal_mask), 0, 255)
    lab[:, :, 2] = np.clip(128.0 + (b - 128.0) * (1.06 + (seal_boost - 1.0) * 0.5 * seal_mask), 0, 255)

    out = cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2BGR)
    out = unsharp_mask(out, amount=0.50, radius=1.0)
    return out


def restore_color_plaque(warped: np.ndarray, params: dict) -> np.ndarray:
    img = cv2.fastNlMeansDenoisingColored(warped, None, h=2.5, hColor=6.5, templateWindowSize=7, searchWindowSize=21)
    img = limited_gray_world(img, strength=0.22)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[:, :, 0]
    lo, hi = np.percentile(L, (0.4, 99.4))
    n = np.clip((L - lo) / max(hi - lo, 25.0), 0.0, 1.0)
    n = apply_scurve(n, 0.18)
    lab[:, :, 0] = np.clip(10.0 + n * 235.0, 0, 255)
    lab[:, :, 1] = np.clip((lab[:, :, 1] - 128.0) * 1.06 + 128.0, 0, 255)
    lab[:, :, 2] = np.clip((lab[:, :, 2] - 128.0) * 1.06 + 128.0, 0, 255)
    out = cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2BGR)
    out = unsharp_mask(out, amount=float(params.get("unsharp_amount", 0.55)), radius=1.0)
    return out


RESTORE_DISPATCH = {
    "bw_vintage": restore_bw_vintage,
    "bw_statue": restore_bw_statue,
    "bw_neutral": restore_bw_neutral,
    "bw_doc": restore_bw_doc,
    "certificate": restore_certificate,
    "color_photo": restore_color_photo,
    "color_cover": restore_color_cover,
    "color_calligraphy": restore_color_calligraphy,
    "color_plaque": restore_color_plaque,
}


def save_webp(bgr: np.ndarray, path: Path, quality: int = 85) -> Tuple[int, int]:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    im = Image.fromarray(rgb)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(str(path), format="WEBP", quality=quality, method=6)
    return im.size


def make_proof_sheet(items: List[Tuple[str, Path]], out_path: Path, cols: int = 4, cell_w: int = 520, cell_h: int = 400, title: str = "") -> None:
    rows = math.ceil(len(items) / cols)
    pad = 14
    header_h = 44 if title else 0
    label_h = 26
    canvas = Image.new("RGB", (cols * cell_w + (cols + 1) * pad, header_h + rows * (cell_h + label_h) + (rows + 1) * pad), (28, 28, 30))
    draw = ImageDraw.Draw(canvas)
    if title:
        draw.text((pad, 12), title, fill=(240, 225, 190))
    for i, (label, img_path) in enumerate(items):
        r = i // cols
        c = i % cols
        x0 = pad + c * (cell_w + pad)
        y0 = header_h + pad + r * (cell_h + label_h + pad)
        # Checkerboard/dark mat frame to expose any accidental white border or edge defect!
        draw.rectangle([x0 - 1, y0 - 1, x0 + cell_w, y0 + cell_h], outline=(110, 95, 70), fill=(48, 46, 44))
        im = Image.open(img_path).convert("RGB")
        im.thumbnail((cell_w - 6, cell_h - 6), Image.LANCZOS)
        px = x0 + (cell_w - im.width) // 2
        py = y0 + (cell_h - im.height) // 2
        canvas.paste(im, (px, py))
        draw.text((x0 + 4, y0 + cell_h + 5), label, fill=(230, 230, 225))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(str(out_path), quality=88)


def make_before_after_sheet(pairs: List[Tuple[str, Path, Path]], out_path: Path) -> None:
    cell_w, cell_h = 760, 620
    pad = 20
    label_h = 34
    canvas = Image.new("RGB", (cell_w * 2 + pad * 3, len(pairs) * (cell_h + label_h + pad) + pad + 40), (24, 24, 26))
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 12), "BEFORE (Raw Rotated Phone Scan Crop)   vs   AFTER (Archival Restoration)", fill=(240, 225, 190))
    for row, (name, raw_p, res_p) in enumerate(pairs):
        y0 = 40 + pad + row * (cell_h + label_h + pad)
        for col, (p, tag) in enumerate([(raw_p, f"BEFORE: {name}"), (res_p, f"AFTER: {name}")]):
            x0 = pad + col * (cell_w + pad)
            draw.rectangle([x0, y0, x0 + cell_w, y0 + cell_h], fill=(42, 42, 42), outline=(100, 90, 72))
            im = Image.open(p).convert("RGB")
            im.thumbnail((cell_w - 8, cell_h - 8), Image.LANCZOS)
            canvas.paste(im, (x0 + (cell_w - im.width) // 2, y0 + (cell_h - im.height) // 2))
            draw.text((x0 + 6, y0 + cell_h + 8), tag, fill=(240, 240, 230))
    canvas.save(str(out_path), quality=90)


def main() -> None:
    only_ids = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    source_files = discover_source_files()
    PROOFS_DIR.mkdir(parents=True, exist_ok=True)

    # Cache loaded upright pages so multi-crop pages (#32-#49, #27-#30, etc.) only decode once!
    page_cache: Dict[str, np.ndarray] = {}

    def get_page(pid: str) -> np.ndarray:
        # Keep cache lean (single page evicted if huge, though 35MB * 50 is ~1.7GB — evict per group)
        if pid not in page_cache:
            if len(page_cache) > 6:
                page_cache.clear()
            page_cache[pid] = load_upright(source_files[pid], pid)
        return page_cache[pid]

    manifest: Dict[str, dict] = {}
    if only_ids and MANIFEST_PATH.exists():
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    compare_lookup = {restored_id: raw_id for restored_id, raw_id in COMPARE_PAIRS}

    # Sort assets by src_page during processing to maximize page_cache hits!
    ordered = sorted(ASSETS, key=lambda a: (a["src_page"], a["id"]))
    restored_paths: Dict[str, Path] = {}

    for spec in ordered:
        aid = spec["id"]
        if only_ids and aid not in only_ids:
            out_p = OUT_IMG_ROOT / spec["category"] / f"{aid}.webp"
            restored_paths[aid] = out_p
            continue

        pid = spec["src_page"]
        img = get_page(pid)
        warped = warp_quad(img, spec["quad"])
        warped = resize_max(warped, spec["max_dim"])

        # Save unedited pixel-aligned raw crop if part of compare showcase
        if aid in compare_lookup:
            raw_id = compare_lookup[aid]
            raw_path = OUT_IMG_ROOT / "compare" / f"{raw_id}.webp"
            save_webp(warped, raw_path, quality=84)

        mode = spec["mode"]
        params = spec.get("params", {})
        restored = RESTORE_DISPATCH[mode](warped, params)

        out_path = OUT_IMG_ROOT / spec["category"] / f"{aid}.webp"
        w, h = save_webp(restored, out_path, quality=spec["quality"])
        restored_paths[aid] = out_path

        thumb_rel: Optional[str] = None
        if spec.get("make_thumb"):
            thumb_img = resize_max(restored, 560)
            thumb_path = OUT_IMG_ROOT / "thumbs" / f"{aid}.webp"
            save_webp(thumb_img, thumb_path, quality=80)
            thumb_rel = f"/images/thumbs/{aid}.webp"

        manifest[aid] = {
            "id": aid,
            "category": spec["category"],
            "src": f"/images/{spec['category']}/{aid}.webp",
            "thumb": thumb_rel,
            "width": w,
            "height": h,
            "aspect": round(w / float(h), 4),
            "sourcePage": f"#{pid}",
            "bookPageNumber": spec["book_page"],
            "year": spec["year"],
            "restorationNote": spec["note"],
            "isColor": bool(spec["is_color"]),
        }
        print(f"  OK  {spec['category']:12s} {aid:40s} {w:4d}x{h:<4d}  ({spec['src_page']})")

    # Keep manifest ordered neatly as in ASSETS
    ordered_manifest = {a["id"]: manifest[a["id"]] for a in ASSETS if a["id"] in manifest}
    MANIFEST_PATH.write_text(json.dumps(ordered_manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved manifest ({len(ordered_manifest)} entries) -> {MANIFEST_PATH}")

    # Generate proof contact sheets covering EVERY asset
    buckets = {
        "proof_1_hero_artifacts_callig": [a for a in ASSETS if a["category"] in ("hero", "artifacts", "calligraphy")],
        "proof_2_certificates": [a for a in ASSETS if a["category"] == "certificates"],
        "proof_3_archive_a": [a for a in ASSETS if a["category"] == "archive"][:16],
        "proof_4_archive_b": [a for a in ASSETS if a["category"] == "archive"][16:32],
        "proof_5_archive_c": [a for a in ASSETS if a["category"] == "archive"][32:],
        "proof_6_portraits": [a for a in ASSETS if a["category"] == "portraits"],
    }
    for name, lst in buckets.items():
        items = [
            (f"{a['id']} [{a['src_page']}]", OUT_IMG_ROOT / a["category"] / f"{a['id']}.webp")
            for a in lst
        ]
        cols = 4 if name != "proof_2_certificates" else 2
        cw, ch = (520, 400) if cols == 4 else (920, 560)
        make_proof_sheet(items, PROOFS_DIR / f"{name}.jpg", cols=cols, cell_w=cw, cell_h=ch, title=name.upper())

    # Before/after comparison proof sheet
    ba_pairs = [
        (rid, OUT_IMG_ROOT / "compare" / f"{raw_id}.webp", OUT_IMG_ROOT / next(a["category"] for a in ASSETS if a["id"] == rid) / f"{rid}.webp")
        for rid, raw_id in COMPARE_PAIRS
    ]
    make_before_after_sheet(ba_pairs, PROOFS_DIR / "proof_7_before_after.jpg")

    # Zoomed 1:1 face check on high-res group photos (#58, #35, #42, #44)
    zoom_checks = [
        ("ch2-1955-01-miyagi-memorial-group", (0.36, 0.34, 0.64, 0.62)),
        ("work-1971-01-police-academy", (0.35, 0.38, 0.65, 0.72)),
        ("karate-1980-01-1st-ogkk-championships", (0.35, 0.35, 0.65, 0.70)),
        ("karate-1967-01-all-okinawa-karate-fed", (0.35, 0.45, 0.65, 0.85)),
    ]
    z_items = []
    for zid, (x0, y0, x1, y1) in zoom_checks:
        p = OUT_IMG_ROOT / "archive" / f"{zid}.webp"
        im = Image.open(p).convert("RGB")
        zw, zh = im.size
        crop = im.crop((int(x0 * zw), int(y0 * zh), int(x1 * zw), int(y1 * zh)))
        zp = PROOFS_DIR / f"_zoom_{zid}.jpg"
        crop.save(str(zp), quality=92)
        z_items.append((f"{zid} (face zoom)", zp))
    make_proof_sheet(z_items, PROOFS_DIR / "proof_8_group_face_zoom.jpg", cols=2, cell_w=860, cell_h=560, title="GROUP PHOTO FACE ZOOM PROOF")

    # Compute total size
    total_bytes = sum(f.stat().st_size for f in OUT_IMG_ROOT.rglob("*.webp"))
    print(f"Total public/images/ WebP size: {total_bytes / (1024 * 1024):.2f} MB across {len(list(OUT_IMG_ROOT.rglob('*.webp')))} files")


if __name__ == "__main__":
    main()
