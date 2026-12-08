import re
from dataclasses import dataclass
from .document_loader import ExtractedPage
from ..config import settings

@dataclass(frozen=True)
class TextChunk:
    text: str
    page_number: int|None
    chunk_index: int

def _word_chunks(text: str,size: int,overlap: int) -> list[str]:
    if size<1 or overlap<0 or overlap>=size:raise ValueError("Chunk overlap must be smaller than a positive chunk size")
    sentences=[]
    for paragraph in re.split(r"\n\s*\n",text):
        sentences.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+",paragraph.strip()) if s.strip())
    chunks=[];current=[]
    for sentence in sentences:
        words=sentence.split()
        if current and len(current)+len(words)>size:
            chunks.append(" ".join(current));current=current[-overlap:] if overlap else []
        while words:
            capacity=size-len(current)
            current.extend(words[:capacity]);words=words[capacity:]
            if len(current)==size:
                chunks.append(" ".join(current));current=current[-overlap:] if overlap else []
    if current:chunks.append(" ".join(current))
    return [chunk for chunk in chunks if chunk]

def chunk_pages(pages: list[ExtractedPage],chunk_words: int|None=None,overlap_words: int|None=None)->list[TextChunk]:
    size=chunk_words or settings.chunk_words;overlap=settings.chunk_overlap_words if overlap_words is None else overlap_words
    chunks=[]
    for page in pages:
        for text in _word_chunks(page.text,size,overlap):chunks.append(TextChunk(text,page.page_number,len(chunks)))
    return chunks
