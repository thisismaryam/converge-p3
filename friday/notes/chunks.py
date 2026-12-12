"""Your notes, cut into labelled chunks (friday-w12 m3, deck s3-w12-d2).

The live app and the CI gate read the notes from the notes/ folder in this repo, so only committed notes reach
them: commit notes you are happy to publish, or a sample set. Private notes stay on your laptop.
"""
import re
from pathlib import Path

NOTES = Path(__file__).resolve().parents[2] / "notes"
MAX_WORDS = 80   # choose it with your test set (deck s3-w12-d2): the smallest size that keeps your answers whole


def load_notes(folder=NOTES):
    """Every .md and .txt file in folder, as {file name: text} (your week 11 load_notes)."""
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(Path(folder).glob("*.md")) + sorted(Path(folder).glob("*.txt"))}


def sections(text):
    """[(heading, paragraph)] in order. A heading line starts with #; a paragraph is a run of lines with no blank line."""
    out, heading, para = [], "", []
    for line in text.splitlines() + [""]:
        line = line.strip()
        if line.startswith("#") or not line:
            if para:
                out.append((heading, " ".join(para)))
                para = []
            if line.startswith("#"):
                heading = line.lstrip("#").strip()
        else:
            para.append(line)
    return out


def chunk_note(name, text, max_words=MAX_WORDS):
    """One note as chunks: [{"chunk_id", "file", "heading", "text"}], cut at the seams, each with its label."""
    chunks = []
    stem = name.rsplit(".", 1)[0]
    # TODO 1 (deck s3-w12-d2, fill "label-fill", and lab-s3v2-cut-it-right): go through sections(text) and pack
    #   whole paragraphs into a chunk while it stays within max_words, never mixing two headings. Give each chunk
    #   chunk_id f"{stem}-{n}" (n counts from 1), its file name and heading, and text that starts with its context
    #   label on the first line, f"{name} > {heading}", then the words.
    return chunks


def all_chunks(folder=NOTES):
    """Every chunk of every note, by chunk_id."""
    out = {}
    for name, text in load_notes(folder).items():
        for c in chunk_note(name, text):
            out[c["chunk_id"]] = c
    return out


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())
