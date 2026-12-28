# Este arquivo é o "painel de controle" do projeto.
# Toda configuração do agente (nome, nível de log, ambiente, qual
# provedor de IA usar) é lida aqui, a partir do arquivo .env —
# nunca digitada direto nos outros arquivos do código.

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Configuração central do agente.

    Essa classe herda de BaseSettings (do Pydantic), que sabe ler
    automaticamente valores de variáveis de ambiente ou de um
    arquivo .env e transformá-los em atributos Python com tipo
    definido (str, int, etc).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- identidade e comportamento geral ---
    agent_name: str = "Atlas"
    log_level: str = "INFO"
    environment: str = "development"

    # --- provedor de modelo de linguagem (LLM) ---
    # "ollama" hoje; no futuro pode virar "openai" sem mudar
    # nenhum outro arquivo além deste e do llm_provider.py.
    llm_provider: str = "ollama"
    ollama_model: str = "llama3.2"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_fast_model: str = "qwen3:1.7b"
    ollama_keep_alive: str = "10m"
    ollama_vision_model: str = "moondream"
    ollama_embedding_model: str = "bge-m3"
    piper_voice: str = "data/voices/pt_BR-faber-medium.onnx"
    voice_record_seconds: int = Field(default=5, ge=1, le=30)
    frontend_origin: str = "http://localhost:5173"
    projects_file: str = "data/projects.json"
    notes_directory: str = "data/notas"
    documents_directory: str = "data/documentos"
    # Vazio usa o perfil padrão do Chrome neste computador.
    chrome_user_data: str = ""
    web_hosts: str = "pt.wikipedia.org,www.gov.br,docs.python.org"

    @field_validator("ollama_base_url")
    @classmethod
    def prefer_ipv4_loopback(cls, value: str) -> str:
        # No Windows, "localhost" tenta IPv6 antes e perde cerca de 2 s por
        # chamada, porque o Ollama escuta só em 127.0.0.1.
        return value.replace("://localhost", "://127.0.0.1", 1)


settings = Settings()
