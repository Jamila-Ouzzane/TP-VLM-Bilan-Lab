"""Shared paths and constants for the TP (VLM extraction of Moroccan balance sheets)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = ROOT / "data" / "pdf"
IMG_DIR = ROOT / "data" / "images"
OUT_DIR = ROOT / "outputs"
DOCS_DIR = ROOT / "docs"

DPI = 200                 # rendering resolution sent to the VLMs
OLLAMA_URL = "http://127.0.0.1:11434"
GEMINI_MODEL = "gemini-3.1-flash-lite"

for d in (PDF_DIR, IMG_DIR, OUT_DIR, DOCS_DIR):
    d.mkdir(parents=True, exist_ok=True)
