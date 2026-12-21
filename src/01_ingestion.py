import json
import re
import fitz
from tqdm import tqdm
from config import PDF_PATH, RAW_JSON_PATH, FOOTNOTE_BOTTOM_FRACTION


def clean_line(text: str) -> str:
    """Normalize whitespace but preserve punctuation and amendment markers."""
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def extract_pdf(pdf_path):
    """
    Extract line-level text, page number, coordinates and font-size hints.
    Coordinates are retained to help distinguish body text from footnotes.
    """
    pdf = fitz.open(pdf_path)
    pages = []

    for page_no, page in enumerate(tqdm(pdf, desc="Extracting PDF"), start=1):
        page_dict = page.get_text("dict", sort=True)
        lines = []

        for block in page_dict.get("blocks", []):
            if "lines" not in block:
                continue

            for line in block["lines"]:
                spans = line.get("spans", [])
                text = clean_line("".join(s.get("text", "") for s in spans))
                if not text:
                    continue

                sizes = [s.get("size", 0) for s in spans if s.get("text", "").strip()]
                max_size = max(sizes) if sizes else 0

                x0, y0, x1, y1 = line.get("bbox", (0, 0, 0, 0))
                lines.append({
                    "text": text,
                    "page": page_no,
                    "x0": round(x0, 2),
                    "y0": round(y0, 2),
                    "x1": round(x1, 2),
                    "y1": round(y1, 2),
                    "font_size": round(max_size, 2),
                    "page_height": round(page.rect.height, 2)
                })

        # Separate likely footnote lines, but retain them in the raw extraction.
        for line in lines:
            line["likely_footnote"] = (
                line["y0"] >= page.rect.height * FOOTNOTE_BOTTOM_FRACTION
                and bool(re.match(r"^\s*\d{1,4}\s*$|^\s*\d{1,4}\s+", line["text"]))
            )

        pages.append({
            "page": page_no,
            "width": round(page.rect.width, 2),
            "height": round(page.rect.height, 2),
            "lines": lines
        })

    pdf.close()
    return pages


def main():
    if not PDF_PATH.exists():
        raise FileNotFoundError(
            f"PDF not found: {PDF_PATH}\n"
            "Copy your PDF into the project's data folder and update config.py."
        )

    pages = extract_pdf(PDF_PATH)
    RAW_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(RAW_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(pages, f, ensure_ascii=False, indent=2)

    total_lines = sum(len(p["lines"]) for p in pages)
    print(f"Extracted {len(pages)} pages and {total_lines} lines.")
    print(f"Saved: {RAW_JSON_PATH}")


if __name__ == "__main__":
    main()
