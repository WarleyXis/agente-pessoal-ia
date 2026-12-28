# Quebra um texto grande em pedaços menores. Um documento inteiro não
# cabe no contexto do modelo, e pedaços pequenos deixam a busca mais
# precisa. O fim de cada pedaço se repete no começo do próximo, para
# que uma frase cortada no meio apareça inteira em pelo menos um deles.

CHUNK_SIZE = 800
CHUNK_OVERLAP = 100


def split_into_chunks(
    text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP
) -> list[str]:
    """Divide o texto em pedaços de até 'chunk_size' caracteres."""
    if overlap >= chunk_size:
        raise ValueError("overlap precisa ser menor que chunk_size")

    text = text.strip()
    chunks = []
    for start in range(0, len(text), chunk_size - overlap):
        chunk = text[start:start + chunk_size].strip()
        if chunk:
            chunks.append(chunk)
        if start + chunk_size >= len(text):
            break
    return chunks
