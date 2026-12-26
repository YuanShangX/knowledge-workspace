import re
from dataclasses import dataclass
from functools import lru_cache

from app.core.settings import settings


@dataclass(frozen=True)
class Page:
    number: int | None
    markdown: str
    method: str


@dataclass(frozen=True)
class Chunk:
    page: int | None
    heading: str | None
    text: str
    method: str


@lru_cache
def splitter():
    from llama_index.core.node_parser import SentenceSplitter
    from tokenizers import Tokenizer

    path = settings().model_root / "bge-m3" / "tokenizer.json"
    if path.exists():
        tokenizer = Tokenizer.from_file(str(path))
        tokenizer.no_padding()
        tokenizer.no_truncation()

        def tokens(text):
            return tokenizer.encode(text, add_special_tokens=False).ids
    else:

        def tokens(text):
            return re.findall(r"[a-zA-Z0-9]+|[^\s]", text)

    return SentenceSplitter(
        chunk_size=520,
        chunk_overlap=64,
        tokenizer=tokens,
        chunking_tokenizer_fn=lambda text: re.split(r"(?<=[。！？!?；])|(?<=\.)\s+", text),
        paragraph_separator="\n\n",
        include_metadata=False,
        include_prev_next_rel=False,
    )


def split(pages: list[Page]) -> list[Chunk]:
    from llama_index.core import Document
    from llama_index.core.node_parser import MarkdownNodeParser

    parser = MarkdownNodeParser.from_defaults(include_prev_next_rel=False)
    chunks = []
    headings = []
    for page in pages:
        if not page.markdown.strip():
            continue
        for node in parser.get_nodes_from_node(Document(text=page.markdown)):
            section = node.get_content().strip()
            header = re.match(r"^(#{1,6})\s+(.+)", section)
            if header:
                depth = len(header[1])
                while headings and headings[-1][0] >= depth:
                    headings.pop()
                headings.append((depth, header[2].strip()))
            heading = " / ".join(t for _, t in headings) or None
            for piece in splitter().split_text(section):
                if piece.strip():
                    chunks.append(Chunk(page.number, heading, piece.strip(), page.method))
    return chunks
