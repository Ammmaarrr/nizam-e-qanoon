"""
Document ingestion pipeline — the complete data pipeline for Pakistani court documents.

Raw documents (FIR, plaint, judgment, statute, medical report, contract, etc.)
    ↓
Text extraction (PyMuPDF for PDFs, plain text otherwise)
    ↓
Cleaning (remove headers, page numbers, normalize whitespace)
    ↓
Chunking (split into semantic chunks of ~300–500 tokens)
    ↓
Tagging (extract metadata: case type, party, witness, date, exhibit, legal issue)
    ↓
Embeddings (Ollama nomic-embed-text → 768-dim vectors)
    ↓
Storage (ChromaDB for vectors, SQLite for structured data)
    ↓
Ready for RAG retrieval during simulation
"""

import re
import hashlib

import database as db
import vector_store as vs

# ============================================================
#  Text extraction
# ============================================================

def _extract_pdf_pages(source, **open_kwargs) -> str:
    """Shared PDF text extraction using PyMuPDF."""
    import fitz
    doc = fitz.open(source, **open_kwargs)
    pages = [page.get_text() for page in doc]
    doc.close()
    return "\n\n".join(pages)


def extract_text_from_bytes(file_bytes: bytes, filename: str) -> str:
    """Extract text from uploaded file bytes (PDF or plain text)."""
    if filename.lower().endswith(".pdf"):
        return _extract_pdf_pages(stream=file_bytes, filetype="pdf")
    try:
        return file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return file_bytes.decode("latin-1")


# ============================================================
#  Cleaning
# ============================================================

def clean_text(raw: str) -> str:
    """
    Clean extracted text:
    - Remove page numbers and headers/footers
    - Normalize whitespace
    - Remove control characters
    - Merge hyphenated line breaks
    """
    text = raw

    # Remove page numbers (patterns like "Page 1 of 5", "- 1 -", standalone numbers)
    text = re.sub(r"\n\s*[-–—]?\s*\d+\s*[-–—]?\s*\n", "\n", text)
    text = re.sub(r"Page\s+\d+\s*(of\s+\d+)?", "", text, flags=re.IGNORECASE)

    # Remove common header/footer patterns
    text = re.sub(r"(CONFIDENTIAL|DRAFT|COPY)\s*\n", "", text, flags=re.IGNORECASE)

    # Merge hyphenated line breaks (e.g. "investi-\ngation" → "investigation")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)

    # Normalize whitespace
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Remove control characters
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)

    return text.strip()


# ============================================================
#  Chunking
# ============================================================

def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """
    Split text into overlapping chunks of approximately chunk_size words.
    Uses paragraph boundaries when possible.
    """
    paragraphs = re.split(r"\n\s*\n", text)

    chunks = []
    current_chunk = []
    current_len = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        para_words = len(para.split())

        # If a single paragraph exceeds chunk_size, split it by sentences
        if para_words > chunk_size:
            sentences = re.split(r"(?<=[.!?])\s+", para)
            for sent in sentences:
                sent_words = len(sent.split())
                if current_len + sent_words > chunk_size and current_chunk:
                    chunks.append(" ".join(current_chunk))
                    # Keep overlap
                    overlap_text = " ".join(current_chunk[-overlap:]) if overlap > 0 else ""
                    current_chunk = [overlap_text] if overlap_text else []
                    current_len = len(overlap_text.split()) if overlap_text else 0
                current_chunk.append(sent)
                current_len += sent_words
        elif current_len + para_words > chunk_size and current_chunk:
            chunks.append(" ".join(current_chunk))
            # Keep overlap
            overlap_words = current_chunk[-1].split()[-overlap:] if overlap > 0 else []
            current_chunk = [" ".join(overlap_words)] if overlap_words else []
            current_len = len(overlap_words)
            current_chunk.append(para)
            current_len += para_words
        else:
            current_chunk.append(para)
            current_len += para_words

    if current_chunk:
        chunks.append(" ".join(current_chunk))

    return [c.strip() for c in chunks if c.strip()]


# ============================================================
#  Tagging (metadata extraction)
# ============================================================

# Pakistani legal patterns
_DATE_PATTERNS = [
    r"\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}",
    r"\d{1,2}[-/]\d{1,2}[-/]\d{2,4}",
    r"\d{4}[-/]\d{1,2}[-/]\d{1,2}",
]

_SECTION_PATTERNS = [
    r"(?:Section|S\.?|Sec\.?)\s*\d+[A-Za-z]?",
    r"Art(?:icle)?\.?\s*\d+[A-Za-z]?",
    r"Order\s+[IVXLC]+\s*(?:Rule\s*\d+)?",
]

_CITATION_PATTERNS = [
    r"PLD\s+\d{4}\s+(?:SC|Lahore|Karachi|Peshawar|Quetta|Islamabad)\s+\d+",
    r"\d{4}\s+SCMR\s+\d+",
    r"\d{4}\s+CLC\s+\d+",
    r"\d{4}\s+MLD\s+\d+",
    r"\d{4}\s+PCrLJ\s+\d+",
    r"\d{4}\s+YLR\s+\d+",
]

_EXHIBIT_PATTERNS = [
    r"(?:Exh(?:ibit)?\.?\s*[-–]?\s*)?(?:EX|P|D)[-–]?\d+",
    r"Exhibit\s+[A-Z]",
]


def extract_metadata(text: str) -> dict:
    """Extract structured metadata from legal text."""
    metadata = {
        "dates": [],
        "sections": [],
        "citations": [],
        "exhibits": [],
        "persons": [],
    }

    # Dates
    for pat in _DATE_PATTERNS:
        metadata["dates"].extend(re.findall(pat, text, re.IGNORECASE))

    # Legal sections
    for pat in _SECTION_PATTERNS:
        metadata["sections"].extend(re.findall(pat, text, re.IGNORECASE))

    # Case citations
    for pat in _CITATION_PATTERNS:
        metadata["citations"].extend(re.findall(pat, text))

    # Exhibits
    for pat in _EXHIBIT_PATTERNS:
        metadata["exhibits"].extend(re.findall(pat, text, re.IGNORECASE))

    # Deduplicate
    for key in metadata:
        metadata[key] = list(set(metadata[key]))

    return metadata


def classify_document(text: str, filename: str = "") -> str:
    """Classify a legal document into a type based on content patterns."""
    text_lower = text.lower()
    fname_lower = filename.lower()

    if "first information report" in text_lower or "fir" in fname_lower:
        return "FIR"
    if "post-mortem" in text_lower or "autopsy" in text_lower:
        return "medical"
    if "forensic" in text_lower or "pfsa" in text_lower or "laboratory" in text_lower:
        return "forensic"
    if "call detail record" in text_lower or "cdr" in text_lower:
        return "documentary"
    if any(p in text_lower for p in ["plaint", "plaintiff", "written statement"]):
        return "plaint"
    if any(p in text_lower for p in ["judgment", "order of the court", "in the matter of"]):
        return "judgment"
    if any(p in text_lower for p in ["act", "ordinance", "section", "whereas"]):
        return "statute"
    if any(p in text_lower for p in ["contract", "agreement", "parties hereto"]):
        return "contract"
    return "other"


# ============================================================
#  Full pipeline
# ============================================================

def ingest_text(text: str, case_id: str, doc_type: str = "",
                filename: str = "", collection: str = "evidence") -> dict:
    """
    Full pipeline: clean → chunk → tag → embed → store.

    Idempotent: if a document with the same filename + case_id already exists,
    returns the existing record without re-embedding.

    Returns summary of what was ingested.
    """
    # Guard: skip if this file is already ingested AND vectors exist in ChromaDB
    if filename and filename != "pasted_text":
        conn = db.get_db()
        if case_id is None:
            existing = conn.execute(
                "SELECT id, doc_type FROM documents WHERE case_id IS NULL AND filename=? LIMIT 1",
                (filename,),
            ).fetchone()
        else:
            existing = conn.execute(
                "SELECT id, doc_type FROM documents WHERE case_id=? AND filename=? LIMIT 1",
                (case_id, filename),
            ).fetchone()
        conn.close()
        if existing:
            doc_id = existing["id"]
            coll = vs.get_collection(collection)
            hits = coll.get(where={"doc_id": str(doc_id)}, limit=1)
            if hits and hits["ids"]:
                cleaned = clean_text(text)
                return {
                    "doc_id": doc_id,
                    "doc_type": existing["doc_type"],
                    "chunks": 0,
                    "total_words": len(cleaned.split()),
                    "metadata": {},
                    "collection": collection,
                    "skipped": True,
                }

    # 1. Clean
    cleaned = clean_text(text)

    # 2. Auto-classify if type not provided
    if not doc_type:
        doc_type = classify_document(cleaned, filename)

    # 3. Extract metadata
    metadata = extract_metadata(cleaned)

    # 4. Store raw document in SQLite (or reuse existing record)
    _fname = filename or "pasted_text"
    reuse_id = None
    if _fname != "pasted_text":
        conn = db.get_db()
        if case_id is None:
            row = conn.execute(
                "SELECT id FROM documents WHERE case_id IS NULL AND filename=? LIMIT 1",
                (_fname,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT id FROM documents WHERE case_id=? AND filename=? LIMIT 1",
                (case_id, _fname),
            ).fetchone()
        conn.close()
        reuse_id = row["id"] if row else None

    if reuse_id:
        doc_id = reuse_id
    else:
        doc_id = db.store_document(
            case_id=case_id,
            doc_type=doc_type,
            filename=_fname,
            raw_text=text,
            cleaned_text=cleaned,
            metadata=metadata,
        )

    # 5. Chunk
    chunks = chunk_text(cleaned)

    # 6. Prepare chunks for vector store
    vector_chunks = []
    for i, chunk in enumerate(chunks):
        chunk_id = f"doc{doc_id}_chunk{i}_{hashlib.md5(chunk[:50].encode()).hexdigest()[:8]}"
        chunk_metadata = {
            "case_id": case_id or "",
            "doc_type": doc_type,
            "doc_id": str(doc_id),
            "chunk_index": i,
            "source": _fname,
        }
        # Add extracted metadata to each chunk
        if metadata["dates"]:
            chunk_metadata["dates"] = ", ".join(metadata["dates"][:5])
        if metadata["sections"]:
            chunk_metadata["sections"] = ", ".join(metadata["sections"][:5])
        if metadata["exhibits"]:
            chunk_metadata["exhibits"] = ", ".join(metadata["exhibits"][:5])

        vector_chunks.append({
            "id": chunk_id,
            "text": chunk,
            "metadata": chunk_metadata,
        })

    # 7. Embed and store in ChromaDB
    if vector_chunks:
        vs.add_chunks(collection, vector_chunks)

    return {
        "doc_id": doc_id,
        "doc_type": doc_type,
        "chunks": len(chunks),
        "total_words": len(cleaned.split()),
        "metadata": metadata,
        "collection": collection,
    }


def ingest_bytes(file_bytes: bytes, filename: str, case_id: str,
                 doc_type: str = "", collection: str = "evidence") -> dict:
    """Extract text from uploaded file bytes and run full pipeline."""
    raw_text = extract_text_from_bytes(file_bytes, filename)
    return ingest_text(raw_text, case_id, doc_type, filename, collection)


# ============================================================
#  Seed exhibits into vector store
# ============================================================

def seed_case1_exhibits():
    """Ingest Case 1 exhibits into the vector store for RAG."""
    exhibits = db.get_exhibits_for_case("c1")
    if not exhibits:
        return {"seeded": 0}

    count = 0
    for ex in exhibits:
        ingest_text(
            text=ex["content"],
            case_id="c1",
            doc_type=ex["type"],
            filename=f"{ex['id']}_{ex['name']}",
            collection="evidence",
        )
        count += 1

    # Also ingest the key precedent principles
    precs = db.get_precedents_for_case("c1")
    for p in precs:
        if p["principle"]:
            vs.add_chunks("judgments", [{
                "id": f"prec_{p['id']}_{hashlib.md5(p['citation'].encode()).hexdigest()[:8]}",
                "text": f"{p['citation']}: {p['principle']}",
                "metadata": {"case_id": "c1", "doc_type": "precedent", "citation": p["citation"]},
            }])

    return {"seeded_exhibits": count, "seeded_precedents": len(precs)}
