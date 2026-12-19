"""Resume upload: PDF, DOCX, TXT or Markdown to plain text."""
import io
import re


class ResumeError(Exception):
    pass


def extract(filename: str, data: bytes) -> str:
    name = filename.lower()
    if len(data) > 10 * 1024 * 1024:
        raise ResumeError('The file is larger than 10 MB.')
    if name.endswith('.pdf'):
        from pypdf import PdfReader
        try:
            text = '\n'.join(p.extract_text() or '' for p in PdfReader(io.BytesIO(data)).pages)
        except Exception as e:  # pypdf raises many kinds
            raise ResumeError(f'Could not read the PDF ({e.__class__.__name__}).')
    elif name.endswith('.docx'):
        import docx
        try:
            d = docx.Document(io.BytesIO(data))
        except Exception as e:
            raise ResumeError(f'Could not read the Word file ({e.__class__.__name__}).')
        parts = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                parts.append(' | '.join(c.text for c in row.cells))
        text = '\n'.join(parts)
    elif name.endswith(('.txt', '.md')):
        text = data.decode('utf-8', errors='replace')
    else:
        raise ResumeError('Upload a PDF, Word (.docx), .txt or .md file.')
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n\s*\n\s*\n+', '\n\n', text).strip()
    if len(text) < 200:
        raise ResumeError('Almost no text came out of this file (a scanned PDF?). Upload a text-based PDF, a .docx, or paste the text.')
    return text
