"""
resume_parser.py — pull plain text out of an uploaded resume.

Supports PDF, DOCX, and plain text/markdown. Returns a clean string.
"""

import io

ALLOWED = {"pdf", "docx", "txt", "md", "text"}


def _ext(filename):
    return filename.lower().rsplit(".", 1)[-1] if "." in filename else ""


def extract_text(filename, data):
    """
    filename : original filename (used to pick a parser)
    data     : raw bytes of the file
    returns  : extracted text (str)
    """
    ext = _ext(filename)

    if ext == "pdf":
        text = _from_pdf(data)
    elif ext == "docx":
        text = _from_docx(data)
    else:
        # txt / md / anything else — best-effort decode
        text = data.decode("utf-8", errors="ignore")

    text = _clean(text)
    if not text.strip():
        raise ValueError(
            "Couldn't read any text from that file. "
            "If it's a scanned/image PDF, paste the text instead."
        )
    return text


def _from_pdf(data):
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    parts = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return "\n".join(parts)


def _from_docx(data):
    import docx

    doc = docx.Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    # include table cells too — resumes often use tables for layout
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    parts.append(cell.text)
    return "\n".join(parts)


def _clean(text):
    # collapse runs of blank lines, strip trailing spaces
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").split("\n")]
    out, blanks = [], 0
    for ln in lines:
        if ln.strip() == "":
            blanks += 1
            if blanks <= 1:
                out.append("")
        else:
            blanks = 0
            out.append(ln)
    return "\n".join(out).strip()
