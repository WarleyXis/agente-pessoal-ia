# Lê documentos do computador e os coloca na base de conhecimento.
# Quem adiciona documentos é a pessoa, pelo painel ou por este comando.
# O agente só consulta a base.
#
# Uso: python -m backend.rag.ingest [arquivo ou pasta]
# Sem caminho, indexa a pasta de documentos e a de notas do Atlas.

import sys
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import requests

from backend.core.config import settings
from backend.rag import vector_store
from backend.rag.chunking import split_into_chunks
from backend.rag.embeddings import embed_texts

SUPPORTED_EXTENSIONS = {".txt", ".md", ".csv", ".pdf"}
IGNORED_DIRS = {".venv", "venv", "node_modules", ".git", "__pycache__"}
MAX_FILE_BYTES = 20 * 1024 * 1024


def extract_text(data: bytes, suffix: str) -> str:
    if suffix == ".pdf":
        from pypdf import PdfReader

        return "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages)
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Codificação "ANSI" do Bloco de Notas em português.
        return data.decode("cp1252", errors="replace")


def collect_files(target: Path) -> list[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() in SUPPORTED_EXTENSIONS else []
    # As pastas ignoradas valem só abaixo do alvo escolhido.
    return [
        path for path in sorted(target.rglob("*"))
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
        and not IGNORED_DIRS.intersection(path.relative_to(target).parts)
    ]


def ingest(targets: list[Path]) -> dict:
    """
    Indexa arquivos novos ou alterados e remove da base os que sumiram
    das pastas informadas. Um arquivo com problema não interrompe os
    demais, mas uma falha do Ollama interrompe a indexação.
    """
    summary: dict = {"indexed": [], "unchanged": 0, "removed": [], "failed": []}
    model = settings.ollama_embedding_model
    known = {item["source"]: item for item in vector_store.list_documents()}
    found: set[str] = set()
    folders = [target.resolve() for target in targets if target.is_dir()]

    for path in sorted({path.resolve() for target in targets for path in collect_files(target)}):
        source = str(path)
        found.add(source)
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                raise ValueError("arquivo maior que 20 MB")
            data = path.read_bytes()
            digest = sha256(data).hexdigest()
            previous = known.get(source)
            if previous and previous["digest"] == digest and previous["model"] == model:
                summary["unchanged"] += 1
                continue
            chunks = split_into_chunks(extract_text(data, path.suffix.lower()))
            if not chunks:
                raise ValueError("sem texto extraível")
        except Exception as error:
            # pypdf levanta exceções variadas em PDFs danificados.
            vector_store.delete_document(source)
            reason = str(error) if type(error) is ValueError else "não foi possível ler o arquivo"
            summary["failed"].append({"name": path.name, "reason": reason})
            continue
        vector_store.replace_document(source, digest, model, chunks, embed_texts(chunks))
        summary["indexed"].append(path.name)

    for source in known.keys() - found:
        if any(Path(source).is_relative_to(folder) for folder in folders):
            vector_store.delete_document(source)
            summary["removed"].append(Path(source).name)
    return summary


def ingest_configured_folders() -> dict:
    documents = Path(settings.documents_directory).expanduser()
    documents.mkdir(parents=True, exist_ok=True)
    return ingest([documents, Path(settings.notes_directory).expanduser()])


def main() -> None:
    if len(sys.argv) > 2:
        sys.exit("Uso: python -m backend.rag.ingest [arquivo ou pasta]")
    if len(sys.argv) == 2 and not Path(sys.argv[1]).exists():
        sys.exit(f"Caminho não encontrado: {sys.argv[1]}")
    try:
        summary = ingest([Path(sys.argv[1])]) if len(sys.argv) == 2 else ingest_configured_folders()
    except requests.RequestException as error:
        sys.exit(
            f"Falha ao gerar embeddings: {error}\n"
            f"Confira se o Ollama está aberto e rode: ollama pull {settings.ollama_embedding_model}"
        )
    for name in summary["indexed"]:
        print(f"Indexado: {name}")
    for name in summary["removed"]:
        print(f"Removido da base: {name}")
    for item in summary["failed"]:
        print(f"Ignorado: {item['name']} ({item['reason']})")
    print(f"Sem alteração: {summary['unchanged']}. Documentos na base: {len(vector_store.list_documents())}.")


if __name__ == "__main__":
    main()
