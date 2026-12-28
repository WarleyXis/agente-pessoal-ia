import json
import os
import zipfile
from datetime import datetime, timedelta
from threading import Thread
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from websockets.sync.server import serve

from backend.api.app import app
from backend.core.config import settings
from backend.core.integrations import IntegrationError
from backend.core.tool_router import relevant_domains
from backend.memory import store
from backend.tools import calendar_tools, chrome_tools, file_tools, github_tools
from backend.tools.registry import build_default_registry

ICAL = "https://calendar.google.com/calendar/ical/eu/private-segredo/basic.ics"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "atlas.db")
    with TestClient(app) as test_client:
        yield test_client


def action(name, /, **arguments):
    """Runs a tool like the agent does. Returns the approval, if any, and a function that finishes the run."""
    execution = app.state.agent.run_action(name, arguments)
    try:
        approval = next(execution)
    except StopIteration as finished:
        return None, finished.value

    def finish(approved=True):
        with pytest.raises(StopIteration) as finished:
            execution.send(approved)
        return finished.value.value
    return approval.arguments, finish


def names(domains=None):
    return {item["function"]["name"] for item in build_default_registry().schemas_for_llm(domains)}


def test_disconnected_services_stay_out_of_unrelated_requests(client):
    assert not names() & {"list_events", "github_info", "read_chrome_tab", "find_files", "control_device"}
    assert "list_events" in names({"calendar"})
    assert "não está conectada" in action("list_events", period="hoje")[1]
    assert "não está conectado" in action("github_info", kind="issues")[1]
    assert "não está conectado" in action("list_chrome_tabs")[1]
    assert "Nenhuma pasta" in action("find_files")[1]


@pytest.mark.parametrize("message, domain", [
    ("o que tenho na agenda hoje?", "calendar"), ("tenho reunião amanhã?", "calendar"),
    ("quais issues estão abertas?", "github"), ("resuma essa aba", "chrome"),
    ("abra o YouTube", "chrome"), ("ache o PDF na pasta de downloads", "files"),
])
def test_router_finds_the_new_domains(message, domain):
    assert domain in relevant_domains(message)


def test_router_keeps_similar_words_apart():
    assert "coding" not in relevant_domains("meus repositórios no github")
    assert "chrome" not in (relevant_domains("pesquise vagas de trabalho na internet") or set())


# Agenda

def calendar_reply(monkeypatch, body, status=200):
    response = Mock(status_code=status, iter_content=lambda chunk_size: [body.encode()])
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    monkeypatch.setattr(calendar_tools.requests, "get", Mock(return_value=response))


def test_calendar_lists_recurring_and_all_day_events(client, monkeypatch):
    today = datetime.now()
    week_ago = today - timedelta(days=7)
    calendar_reply(monkeypatch, "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:teste", "X-WR-CALNAME:Pessoal",
        "BEGIN:VEVENT", "UID:1", f"DTSTART:{week_ago:%Y%m%d}T150000", f"DTEND:{week_ago:%Y%m%d}T160000",
        "RRULE:FREQ=WEEKLY", "SUMMARY:Dentista", "LOCATION:Centro", "END:VEVENT",
        "BEGIN:VEVENT", "UID:2", f"DTSTART;VALUE=DATE:{today:%Y%m%d}", "SUMMARY:Aniversário", "END:VEVENT",
        "BEGIN:VEVENT", "UID:3", f"DTSTART:{today:%Y%m%d}T170000", "STATUS:CANCELLED", "SUMMARY:Cancelado", "END:VEVENT",
        "END:VCALENDAR", "",
    ]))
    assert client.put("/api/connections/calendar", json={"url": ICAL}).json() == {"detail": "Pessoal"}
    assert "segredo" not in client.get("/api/connections").text
    text = action("list_events", period="hoje")[1]
    assert text.index("dia inteiro: Aniversário") < text.index("15:00: Dentista (Centro)")
    assert "Cancelado" not in text
    assert "Nenhum compromisso" in action("list_events", period="amanhã")[1]
    assert text.count("Dentista") == 1 and action("list_events", period="próximos 30 dias")[1].count("Dentista") == 5
    client.delete("/api/connections/calendar")
    assert "não está conectada" in action("list_events", period="hoje")[1]


def test_calendar_refuses_bad_addresses_without_showing_them(client, monkeypatch):
    calendar_reply(monkeypatch, "<html>login</html>")
    for url in ["http://exemplo.com/a.ics", "qualquer coisa", ICAL]:
        assert client.put("/api/connections/calendar", json={"url": url}).status_code == 422
    calendar_reply(monkeypatch, "", status=404)
    failure = client.put("/api/connections/calendar", json={"url": ICAL})
    assert failure.status_code == 422 and "segredo" not in failure.text


def test_new_event_opens_filled_after_approval(client, monkeypatch):
    opened = Mock()
    monkeypatch.setattr(calendar_tools, "open_page", opened)
    event = {"title": "Dentista", "date": "2026-12-29", "time": "23:30"}
    approval, finish = action("create_event", **event)
    assert approval == {"Título": "Dentista", "Quando": "terça-feira, 29/12/2026, das 23:30 às 00:30"}
    opened.assert_not_called()
    assert "clicar em Salvar" in finish()
    query = parse_qs(urlsplit(opened.call_args.args[0]).query)
    assert query["dates"] == ["20261229T233000/20261230T003000"]
    assert "válidos" in action("create_event", **{**event, "date": "2026-02-31"})[1]


# GitHub

@pytest.fixture
def github(client, monkeypatch):
    replies = {
        "/user": {"login": "ana"},
        "/user/repos": [
            {"full_name": f"ana/{name}", "private": True, "pushed_at": "2026-12-20T10:00:00Z", "created_at": ""}
            for name in ("agente-pessoal-ia", "site", "site-antigo")
        ],
        "/search/issues": {"items": [{
            "repository_url": "https://api.github.com/repos/ana/site", "number": 7, "title": "Corrigir menu",
            "user": {"login": "bia"}, "created_at": "2026-12-01T10:00:00Z",
        }]},
        "/repos/ana/agente-pessoal-ia/commits": [
            {"commit": {"message": "Fase 15\n\ndetalhe", "author": {"name": "Ana", "date": "2026-12-26T10:00:00Z"}}},
        ],
        "/repos/ana/site/issues": {"number": 8, "html_url": "https://github.com/ana/site/issues/8"},
    }
    call = Mock(side_effect=lambda method, url, **_: Mock(
        status_code=201 if method == "POST" else 200, json=lambda: replies[url.removeprefix(github_tools.API)],
    ))
    monkeypatch.setattr(github_tools.requests, "request", call)
    assert client.put("/api/connections/github", json={"token": "ghp_segredo"}).json() == {"detail": "ana"}
    return call


def test_github_lists_work_and_hides_the_token(client, github):
    assert "ghp_segredo" not in client.get("/api/connections").text
    assert "ana/agente-pessoal-ia (privado), atualizado em 20/12/2026" in action("github_info", kind="repositórios")[1]
    assert "ana/site #7: Corrigir menu (por bia, 01/12/2026)" in action("github_info", kind="pull requests")[1]
    assert github.call_args.kwargs["params"]["q"] == "user:ana is:open is:pr"
    commits = action("github_info", kind="commits", repository="agente pessoal ia")[1]
    assert "26/12/2026, Ana: Fase 15" in commits and "detalhe" not in commits


def test_issue_shows_the_real_repository_before_approval(github):
    approval, finish = action("create_github_issue", repository="Site", title="Erro no menu")
    assert approval == {"Repositório": "ana/site", "Título": "Erro no menu"}
    assert all(call.args[0] == "GET" for call in github.call_args_list)
    assert "Issue #8" in finish()
    assert github.call_args.args == ("POST", "https://api.github.com/repos/ana/site/issues")
    assert "Repositório não encontrado" in action("create_github_issue", repository="outro", title="x")[1]


def test_refused_token_is_not_saved(client, monkeypatch):
    monkeypatch.setattr(github_tools.requests, "request", Mock(return_value=Mock(status_code=401)))
    assert client.put("/api/connections/github", json={"token": "velho"}).status_code == 422
    assert "não está conectado" in action("github_info", kind="issues")[1]


# Chrome

@pytest.fixture
def browser(client, tmp_path, monkeypatch):
    """A small server that answers like Chrome does."""
    tabs = {
        "1": {"title": "Caixa de entrada", "url": "https://mail.exemplo.com/", "state": "hidden", "text": "Oi"},
        "2": {"title": "Notícias", "url": "https://jornal.exemplo.com/", "state": "visible", "text": "Manchete\n\n  do dia "},
    }

    def answer(socket):
        for raw in socket:
            message = json.loads(raw)
            method, params = message["method"], message["params"]
            result = {}
            if method == "Target.getTargets":
                result = {"targetInfos": [
                    {"targetId": key, "type": "page", "title": tab["title"], "url": tab["url"]} for key, tab in tabs.items()
                ] + [{"targetId": "9", "type": "page", "title": "Ajustes", "url": "chrome://settings"}]}
            elif method == "Target.attachToTarget":
                result = {"sessionId": params["targetId"]}
            elif method == "Runtime.evaluate":
                tab = tabs[message["sessionId"]]
                result = {"result": {"value": tab["state" if "visibility" in params["expression"] else "text"]}}
            elif method == "Target.createTarget":
                tabs["3"] = {"title": "Nova", "url": params["url"], "state": "visible", "text": ""}
            socket.send(json.dumps({"method": "Target.targetInfoChanged", "params": {}}))
            socket.send(json.dumps({"id": message["id"], "result": result}))

    monkeypatch.setattr(settings, "chrome_user_data", str(tmp_path))
    with serve(answer, "127.0.0.1", 0) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        port = server.socket.getsockname()[1]
        (tmp_path / "DevToolsActivePort").write_text(f"{port}\n/devtools/browser/abc")
        yield tabs
        chrome_tools.chrome.close()
        server.shutdown()


def test_chrome_reads_only_the_approved_tab(client, browser):
    assert client.put("/api/connections/chrome").json() == {"detail": "Abas abertas: 2"}
    listing = action("list_chrome_tabs")[1]
    assert "Caixa de entrada (mail.exemplo.com)" in listing and "Ajustes" not in listing
    approval, finish = action("read_chrome_tab")
    assert approval == {"Aba": "Notícias", "Endereço": "https://jornal.exemplo.com/"}
    assert finish().endswith("Manchete\ndo dia")
    _, finish = action("read_chrome_tab", tab="caixa")
    browser["1"]["url"] = "https://banco.exemplo.com/"
    assert "mudou de página" in finish()
    browser["2"]["state"] = "hidden"
    assert "Pergunte ao usuário" in action("read_chrome_tab")[1]


def test_pages_open_after_approval(client, browser):
    client.put("/api/connections/chrome")
    approval, finish = action("open_page", search="previsão do tempo")
    assert approval == {"url": "https://www.google.com/search?q=previs%C3%A3o+do+tempo"}
    assert "3" not in browser
    finish()
    assert browser["3"]["url"] == approval["url"]
    assert action("open_page", url="youtube.com")[0] == {"url": "https://youtube.com"}
    for url in ["file:///C:/Windows", "javascript://alert(1)", "chrome://settings"]:
        assert "endereço de site válido" in action("open_page", url=url)[1]


def test_chrome_without_permission_explains_what_to_do(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "chrome_user_data", str(tmp_path))
    failure = client.put("/api/connections/chrome")
    assert failure.status_code == 422 and "chrome://inspect" in failure.json()["detail"]
    (tmp_path / "DevToolsActivePort").write_text("1\n/devtools/browser/antigo")
    assert client.put("/api/connections/chrome").status_code == 422
    assert not next(item for item in client.get("/api/connections").json() if item["id"] == "chrome")["connected"]


# Arquivos

@pytest.fixture
def folder(client, tmp_path):
    home = tmp_path / "Documentos"
    (home / "Casa").mkdir(parents=True)
    (home / "node_modules").mkdir()
    (home / "Casa" / "Contrato Aluguel.txt").write_text("Vence dia 10.", encoding="utf-8")
    (home / "Casa" / "contrato antigo.txt").write_text("Velho", encoding="utf-8")
    (home / "node_modules" / "contrato.txt").write_text("x")
    (home / "instalador.exe").write_text("x")
    (tmp_path / "segredo.txt").write_text("fora")
    assert client.put("/api/connections/files", json={"folders": [str(home)]}).status_code == 200
    return home


def test_files_are_found_and_read_by_name(folder):
    os.utime(folder / "Casa" / "contrato antigo.txt", (0, 0))
    listing = action("find_files", name="CONTRATO")[1]
    assert listing.startswith("Arquivos encontrados: 2") and listing.index("Aluguel") < listing.index("contrato antigo")
    assert action("read_user_file", file="contrato aluguel")[1].endswith("Vence dia 10.")
    assert "Há mais de um arquivo" in action("read_user_file", file="contrato")[1]
    with zipfile.ZipFile(folder / "carta.docx", "w") as archive:
        space = file_tools.WORD_TEXT.strip("{}")
        archive.writestr("word/document.xml", f'<w:document xmlns:w="{space}"><w:p><w:t>Olá</w:t></w:p></w:document>')
    assert action("read_user_file", file="carta.docx")[1].endswith("Olá")
    (folder / "ruim.docx").write_text("não é um zip")
    assert "Word" in action("read_user_file", file="ruim.docx")[1]


def test_files_outside_the_chosen_folders_stay_closed(client, folder, tmp_path):
    outside = tmp_path / "segredo.txt"
    assert "fora das pastas" in action("read_user_file", file=str(outside))[1]
    assert "fora das pastas" in action("read_user_file", file=str(folder / ".." / "segredo.txt"))[1]
    (folder / "atalho.txt").symlink_to(outside)
    assert "fora das pastas" in action("read_user_file", file="atalho.txt")[1]
    assert "ficam de fora" in action("open_file", file="instalador.exe")[1]
    assert action("open_file", file="Contrato Aluguel.txt")[0] == {"file": str(folder / "Casa" / "Contrato Aluguel.txt")}
    for wrong in ["relativa", str(tmp_path / "nada"), os.path.abspath(os.sep)]:
        assert client.put("/api/connections/files", json={"folders": [wrong]}).status_code == 422
    client.put("/api/connections/files", json={"folders": []})
    with pytest.raises(IntegrationError):
        file_tools.allowed_folders()
