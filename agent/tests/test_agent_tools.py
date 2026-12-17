
import asyncio
import json

import pytest

from agents import Usage
from agents.tool_context import ToolContext

from agent import run_agent


class FakeResponse:
    def __init__(self, status_code=200, data=None):
        self.status_code = status_code
        self.data = data or {}

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise run_agent.httpx.HTTPStatusError(
                "HTTP error",
                request=run_agent.httpx.Request("GET", "http://test"),
                response=run_agent.httpx.Response(self.status_code),
            )


def executar_ferramenta(ferramenta, argumentos):
    argumentos_json = json.dumps(argumentos)

    contexto = ToolContext(
        context=None,
        usage=Usage(),
        tool_name=ferramenta.name,
        tool_call_id="test_tool_call",
        tool_arguments=argumentos_json,
    )

    return asyncio.run(
        ferramenta.on_invoke_tool(
            contexto,
            argumentos_json,
        )
    )


@pytest.fixture(autouse=True)
def resetar_token():
    run_agent._token = None
    yield
    run_agent._token = None


def test_classificar_intencao_retorna_predicao(monkeypatch):
    monkeypatch.setattr(
        run_agent,
        "obter_token",
        lambda: "token_teste",
    )

    def fake_post(url, **kwargs):
        assert url.endswith("/classify")
        assert kwargs["headers"]["Authorization"] == "Bearer token_teste"
        assert kwargs["json"]["text"] == "Where is my order?"

        return FakeResponse(
            data={
                "intent": "track_order",
                "confidence": 0.96,
                "model_version": "svm_linear",
            }
        )

    monkeypatch.setattr(run_agent.httpx, "post", fake_post)

    resultado = executar_ferramenta(
        run_agent.classificar_intencao,
        {"texto_do_cliente": "Where is my order?"},
    )

    assert "intent=track_order" in resultado
    assert "confidence=0.96" in resultado
    assert "model_version=svm_linear" in resultado


def test_consultar_pedido_retorna_dados(monkeypatch):
    monkeypatch.setattr(
        run_agent,
        "obter_token",
        lambda: "token_teste",
    )

    def fake_get(url, **kwargs):
        assert url.endswith("/orders/2")
        assert kwargs["headers"]["Authorization"] == "Bearer token_teste"

        return FakeResponse(
            data={
                "id": 2,
                "product_name": "Mouse Gamer",
                "status": "shipped",
            }
        )

    monkeypatch.setattr(run_agent.httpx, "get", fake_get)

    resultado = executar_ferramenta(
        run_agent.consultar_pedido,
        {"order_id": 2},
    )

    assert "order_id=2" in resultado
    assert "product_name=Mouse Gamer" in resultado
    assert "status=shipped" in resultado


def test_consultar_pedido_retorna_nao_encontrado(monkeypatch):
    monkeypatch.setattr(
        run_agent,
        "obter_token",
        lambda: "token_teste",
    )

    monkeypatch.setattr(
        run_agent.httpx,
        "get",
        lambda *args, **kwargs: FakeResponse(status_code=404),
    )

    resultado = executar_ferramenta(
        run_agent.consultar_pedido,
        {"order_id": 999},
    )

    assert resultado == "Order not found."


def test_consultar_pedido_retorna_acesso_negado(monkeypatch):
    monkeypatch.setattr(
        run_agent,
        "obter_token",
        lambda: "token_teste",
    )

    monkeypatch.setattr(
        run_agent.httpx,
        "get",
        lambda *args, **kwargs: FakeResponse(status_code=403),
    )

    resultado = executar_ferramenta(
        run_agent.consultar_pedido,
        {"order_id": 1},
    )

    assert resultado == (
        "Access denied: this order belongs to another customer."
    )
