# Transforma textos em vetores que representam o significado deles,
# usando um modelo local no Ollama. Textos com significado parecido
# geram vetores parecidos, o que permite buscar por sentido.

import requests

from backend.core.config import settings
from backend.core.llm_provider import OllamaResponseError
from backend.core.ollama_timing import current_timing

BATCH_SIZE = 16


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Devolve um vetor para cada texto recebido, na mesma ordem."""
    timing = current_timing.get()
    if timing is not None:
        # As mensagens de erro da API citam o modelo que falhou.
        timing.model = settings.ollama_embedding_model

    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start:start + BATCH_SIZE]
        response = requests.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/embed",
            json={
                "model": settings.ollama_embedding_model,
                "input": batch,
                "keep_alive": settings.ollama_keep_alive,
            },
            timeout=(5, 300),
        )
        response.raise_for_status()
        try:
            received = response.json()["embeddings"]
        except (ValueError, KeyError, TypeError) as error:
            raise OllamaResponseError("O Ollama retornou embeddings inválidos.") from error
        if not isinstance(received, list) or len(received) != len(batch):
            raise OllamaResponseError("O Ollama retornou embeddings inválidos.")
        vectors.extend(received)
    return vectors
