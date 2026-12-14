import re
from pathlib import Path
from typing import Any, Dict, List
from fastapi import HTTPException


def extract_pdf_text(file_path: Path) -> str:
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(file_path))
        parts = [p.extract_text().strip() for p in reader.pages if p.extract_text() and p.extract_text().strip()]
        text = "\n\n".join(parts).strip()
        if len(text) < 20:
            raise HTTPException(status_code=400, detail="No extractable text found in PDF.")
        return text
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to read PDF: {exc}")


def extract_docx_text(file_path: Path) -> str:
    try:
        from docx import Document
        doc = Document(str(file_path))
        text = "\n\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip()).strip()
        if len(text) < 20:
            raise HTTPException(status_code=400, detail="No readable text found in DOCX.")
        return text
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to read DOCX: {exc}")


def extract_raw_text(file_path: Path) -> str:
    try:
        content = file_path.read_text(encoding="utf-8", errors="replace").strip()
        if len(content) < 15:
            raise HTTPException(status_code=400, detail="Text file is empty or too short to process.")
        return content
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to read text file: {exc}")


def text_to_segments(text: str) -> List[Dict[str, Any]]:
    """Convert paragraphs/sentences into virtual timestamped segments for uniform analysis."""
    blocks = [p.strip() for p in text.split("\n\n") if len(p.strip()) > 30]
    if not blocks:
        blocks = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 20]
    segments: List[Dict[str, Any]] = []
    t_cur = 0.0
    for blk in blocks:
        dur = max(5.0, min(30.0, (len(blk.split()) / 150.0) * 60.0))
        segments.append({"start": round(t_cur, 2), "end": round(t_cur + dur, 2), "text": blk})
        t_cur += dur
    return segments
