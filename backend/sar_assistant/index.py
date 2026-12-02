"""Local vector index (Chroma, on disk) with case-scoped retrieval.

Embeddings use Chroma's bundled all-MiniLM-L6-v2 ONNX model, which runs on
the CPU. Nothing is sent to a remote service while indexing or retrieving.
"""

from dataclasses import dataclass
from typing import List, Optional

import chromadb
from chromadb.config import Settings as ChromaSettings
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

from .cases import case_evidence, list_case_dirs, load_case
from .config import Settings, get_settings


@dataclass
class Hit:
    source_id: str
    source_type: str
    text: str
    distance: float


def _client(settings: Settings):
    settings.index_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(
        path=str(settings.index_dir),
        settings=ChromaSettings(anonymized_telemetry=False))


def _collection(settings: Settings, create: bool = False):
    client = _client(settings)
    kwargs = dict(name=settings.collection, embedding_function=DefaultEmbeddingFunction(),
                  metadata={"hnsw:space": "cosine"})
    return client.get_or_create_collection(**kwargs) if create else client.get_collection(
        name=settings.collection, embedding_function=DefaultEmbeddingFunction())


def build_index(settings: Optional[Settings] = None, split: str = "dev") -> int:
    """(Re)build the collection from every case in the split. Returns chunk count."""
    settings = settings or get_settings()
    client = _client(settings)
    if settings.collection in [c.name for c in client.list_collections()]:
        client.delete_collection(settings.collection)
    collection = _collection(settings, create=True)

    ids, docs, metas = [], [], []
    for case_dir in list_case_dirs(settings.dataset_dir, split):
        case = load_case(case_dir)
        for ev in case_evidence(case):
            ids.append(f"{case.case_id}::{ev.source_id}")
            docs.append(ev.text)
            metas.append({"case_id": case.case_id, "source_id": ev.source_id,
                          "source_type": ev.source_type, **ev.meta})
    collection.add(ids=ids, documents=docs, metadatas=metas)
    return len(ids)


def retrieve(case_id: str, query: str, top_k: Optional[int] = None,
             settings: Optional[Settings] = None) -> List[Hit]:
    """Dense retrieval restricted to one case, so evidence never crosses cases."""
    settings = settings or get_settings()
    collection = _collection(settings)
    result = collection.query(query_texts=[query], n_results=top_k or settings.top_k,
                              where={"case_id": case_id})
    hits = []
    for doc, meta, dist in zip(result["documents"][0], result["metadatas"][0],
                               result["distances"][0]):
        if meta["case_id"] != case_id:  # defence in depth
            continue
        hits.append(Hit(meta["source_id"], meta["source_type"], doc, round(float(dist), 4)))
    return hits
