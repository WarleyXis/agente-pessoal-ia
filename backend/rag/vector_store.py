# Guarda os trechos dos documentos com seus vetores em SQLite e acha os
# mais parecidos com uma pergunta comparando todos com numpy, o que é
# rápido para uso pessoal. Se a base crescer muito, só este arquivo
# precisa mudar para usar um banco vetorial dedicado.
#
# O banco é separado do memory.db: apagar o histórico de conversas não
# apaga os documentos indexados.

import sqlite3
from contextlib import contextmanager
from pathlib import Path

import numpy as np

DB_PATH = Path("data") / "knowledge.db"


@contextmanager
def _db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                source TEXT PRIMARY KEY,
                digest TEXT NOT NULL,
                model TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chunks (
                source TEXT NOT NULL,
                position INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding BLOB NOT NULL,
                PRIMARY KEY (source, position)
            )
        """)
        with conn:
            yield conn
    finally:
        conn.close()


def replace_document(
    source: str, digest: str, model: str, chunks: list[str], embeddings: list[list[float]]
) -> None:
    """Troca a versão guardada de um documento em uma única transação."""
    rows = [
        (source, position, text, np.asarray(vector, dtype=np.float32).tobytes())
        for position, (text, vector) in enumerate(zip(chunks, embeddings, strict=True))
    ]
    with _db() as conn:
        conn.execute("DELETE FROM chunks WHERE source = ?", (source,))
        conn.execute("INSERT OR REPLACE INTO documents VALUES (?, ?, ?)", (source, digest, model))
        conn.executemany("INSERT INTO chunks VALUES (?, ?, ?, ?)", rows)


def delete_document(source: str) -> None:
    with _db() as conn:
        conn.execute("DELETE FROM chunks WHERE source = ?", (source,))
        conn.execute("DELETE FROM documents WHERE source = ?", (source,))


def list_documents() -> list[dict]:
    with _db() as conn:
        rows = conn.execute("""
            SELECT source, digest, model,
                   (SELECT COUNT(*) FROM chunks WHERE chunks.source = documents.source)
            FROM documents ORDER BY source
        """).fetchall()
    return [
        {"source": source, "digest": digest, "model": model, "chunks": chunks}
        for source, digest, model, chunks in rows
    ]


def search(query_embedding: list[float], model: str, top_k: int = 4) -> list[dict]:
    """
    Devolve os trechos mais parecidos com a pergunta, do mais ao menos
    parecido. Só compara vetores do mesmo modelo de embeddings, porque
    vetores de modelos diferentes não são comparáveis.
    """
    with _db() as conn:
        rows = conn.execute(
            "SELECT source, content, embedding FROM chunks JOIN documents USING (source) WHERE model = ?",
            (model,),
        ).fetchall()
    if not rows:
        return []

    matrix = np.vstack([np.frombuffer(blob, dtype=np.float32) for _, _, blob in rows])
    query = np.asarray(query_embedding, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query)
    scores = (matrix @ query) / np.maximum(norms, 1e-10)
    best = np.argsort(scores)[::-1][:top_k]
    return [
        {"source": rows[i][0], "content": rows[i][1], "score": float(scores[i])}
        for i in best
    ]
