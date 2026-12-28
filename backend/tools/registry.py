# O registro é onde todas as ferramentas disponíveis ficam
# cadastradas. O Agent não conhece as ferramentas diretamente — ele
# pergunta ao registro "quais ferramentas existem?" e "execute a
# ferramenta X com esses argumentos".

from backend.tools.base import Tool
from backend.tools.browser_tools import OpenUrlTool, SearchWebTool
from backend.tools.calendar_tools import CreateEventTool, ListEventsTool
from backend.tools.chrome_tools import ListChromeTabsTool, OpenPageTool, ReadChromeTabTool
from backend.tools.coding_tools import GitInfoTool, ReadFileTool, RunTestsTool
from backend.tools.computer_tools import ClickAtTool, OpenApplicationTool, TypeTextTool
from backend.tools.file_tools import FindFilesTool, OpenFileTool, ReadUserFileTool
from backend.tools.github_tools import CreateGithubIssueTool, GithubInfoTool
from backend.tools.home_tools import ControlDeviceTool
from backend.tools.knowledge_tools import SearchDocumentsTool
from backend.tools.note_tools import SaveNoteTool
from backend.tools.system_tools import GetCurrentTimeTool, ListFilesTool
from backend.tools.vision_tools import DescribeScreenTool


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def schemas_for_llm(self, domains: set[str] | None = None) -> list[dict]:
        """
        Monta a lista de ferramentas no formato que os modelos de IA
        esperam para 'function calling'. Se 'domains' for informado,
        só inclui ferramentas desses domínios — usado para reduzir
        quantas ferramentas o modelo vê de uma vez. Sem filtro, as
        ferramentas de serviços não conectados ficam de fora. Com filtro,
        elas entram para poder explicar como conectar.
        """
        if domains is None:
            tools = [t for t in self._tools.values() if t.available()]
        else:
            tools = [t for t in self._tools.values() if t.domain in domains]

        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters_schema(),
                },
            }
            for tool in tools
        ]


def build_default_registry() -> ToolRegistry:
    """Cria um registro já com as ferramentas padrão cadastradas."""
    registry = ToolRegistry()
    registry.register(GetCurrentTimeTool())
    registry.register(ListFilesTool())
    registry.register(DescribeScreenTool())
    registry.register(OpenApplicationTool())
    registry.register(ClickAtTool())
    registry.register(TypeTextTool())
    registry.register(OpenUrlTool())
    registry.register(SearchWebTool())
    registry.register(ReadFileTool())
    registry.register(SaveNoteTool())
    registry.register(RunTestsTool())
    registry.register(GitInfoTool())
    registry.register(SearchDocumentsTool())
    registry.register(ControlDeviceTool())
    registry.register(ListEventsTool())
    registry.register(CreateEventTool())
    registry.register(GithubInfoTool())
    registry.register(CreateGithubIssueTool())
    registry.register(ListChromeTabsTool())
    registry.register(ReadChromeTabTool())
    registry.register(OpenPageTool())
    registry.register(FindFilesTool())
    registry.register(ReadUserFileTool())
    registry.register(OpenFileTool())

    return registry