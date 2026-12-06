
"""Agente de atendimento E-ComShield com OpenAI Agents SDK e Google Gemini.

Utiliza o endpoint /classify do backend FastAPI, protegido por JWT,
para classificar mensagens de clientes.
"""

from __future__ import annotations

from pathlib import Path
from dotenv import load_dotenv

from pydantic import BaseModel, Field, ValidationError

import asyncio
import os
import sys

import httpx
from agents import (
    Agent,
    AsyncOpenAI,
    ModelSettings,
    OpenAIChatCompletionsModel,
    Runner,
    function_tool,
    SQLiteSession,
    set_tracing_disabled,
)

AGENT_DIR = Path(__file__).resolve().parent
load_dotenv(AGENT_DIR / ".env")

CLASSIFY_API_BASE = os.environ.get(
    "CLASSIFY_API_BASE",
    "http://127.0.0.1:8000",
).rstrip("/")

GEMINI_MODEL = os.environ.get(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite",
)

SYSTEM_PROMPT = """
You are the E-ComShield customer service assistant.

For every new customer message, call the `classificar_intencao` tool
before responding.

Use the predicted intent and confidence to guide your response.

- If the customer asks about an order's status or delivery,
  use `consultar_pedido` when an order ID is available.
- Only report order information returned by the API.
- If the order ID is missing, ask the customer for it.
- If access is denied, explain that the order cannot be accessed.
- If the order is not found, communicate that clearly.
- If the intent is `human_agent`, explain that the conversation
  will be transferred to a human support representative.
- Never invent order statuses, prices, or delivery deadlines.
- The API enforces ownership and authorization of orders.
- The classifier was trained with English messages, so always
  respond in English.
- Keep responses concise, between two and four sentences.
"""

set_tracing_disabled(disabled=True)


def obter_token() -> str:
    """Obtém um JWT por meio do endpoint OAuth2 da API."""
    resposta = httpx.post(
        f"{CLASSIFY_API_BASE}/auth/token",
        data={
            "username": os.environ["ECOMSHIELD_USERNAME"],
            "password": os.environ["ECOMSHIELD_PASSWORD"],
        },
        timeout=15,
    )
    resposta.raise_for_status()
    return resposta.json()["access_token"]


_token: str | None = None

class ConsultaPedidoInput(BaseModel):
    order_id: int = Field(
        gt=0,
        description="Identificador positivo do pedido do cliente.",
    )
@function_tool
def classificar_intencao(texto_do_cliente: str) -> str:
    """Classifica a intenção de uma mensagem usando a API E-ComShield.

    Args:
        texto_do_cliente: Mensagem original enviada pelo cliente.
    """
    global _token

    try:
        entrada = ConsultaPedidoInput(order_id=order_id)
        order_id = entrada.order_id
    except ValidationError:
        return "O identificador do pedido deve ser um número inteiro positivo."

    if _token is None:
        try:
            _token = obter_token()
            print("[AUTH] JWT obtido com sucesso")
        except Exception as exc:
            print(f"[ERRO AUTH] {type(exc).__name__}: {exc}")
            raise

    try:
        resposta = httpx.post(
            f"{CLASSIFY_API_BASE}/classify",
            headers={"Authorization": f"Bearer {_token}"},
            json={"text": texto_do_cliente},
            timeout=httpx.Timeout(60.0, connect=10.0),
        )

        print(f"[CLASSIFY] HTTP {resposta.status_code}")

        if resposta.status_code == 401:
            print("[AUTH] JWT rejeitado; renovando token")
            _token = obter_token()

            resposta = httpx.post(
                f"{CLASSIFY_API_BASE}/classify",
                headers={"Authorization": f"Bearer {_token}"},
                json={"text": texto_do_cliente},
                timeout=httpx.Timeout(60.0, connect=10.0),
            )

    except Exception as exc:
        print(f"[ERRO CLASSIFY] {type(exc).__name__}: {exc}")
        raise

    resposta.raise_for_status()
    dados = resposta.json()

    intent = dados["intent"]
    confidence = float(dados["confidence"])
    model_version = dados.get("model_version", "nao_informada")

    print(
        f"[CLASSIFY] HTTP {resposta.status_code} | "
        f"intent={intent} | confidence={confidence:.4f} | "
        f"model={model_version}"
    )

    return (
        f"intent={intent} "
        f"confidence={confidence} "
        f"model_version={model_version}"
    )


@function_tool
def consultar_pedido(order_id: int) -> str:
    """Consulta o status de um pedido pertencente ao cliente autenticado.

    Args:
        order_id: Identificador numérico do pedido.
    """
    global _token

    if _token is None:
        _token = obter_token()
        print("[AUTH] JWT obtido com sucesso")

    try:
        resposta = httpx.get(
            f"{CLASSIFY_API_BASE}/orders/{order_id}",
            headers={"Authorization": f"Bearer {_token}"},
            timeout=15,
        )

        if resposta.status_code == 401:
            print("[AUTH] JWT rejeitado; renovando token")
            _token = obter_token()

            resposta = httpx.get(
                f"{CLASSIFY_API_BASE}/orders/{order_id}",
                headers={"Authorization": f"Bearer {_token}"},
                timeout=15,
            )

    except httpx.RequestError as exc:
        print(f"[ERRO ORDER] {type(exc).__name__}: {exc}")
        raise

    if resposta.status_code == 403:
        return "Access denied: this order belongs to another customer."

    if resposta.status_code == 404:
        return "Order not found."

    resposta.raise_for_status()

    pedido = resposta.json()

    print(
        f"[ORDER] HTTP {resposta.status_code} | "
        f"id={pedido['id']} | "
        f"status={pedido['status']}"
    )

    return (
        f"order_id={pedido['id']} "
        f"product_name={pedido['product_name']} "
        f"status={pedido['status']}"
    )



gemini_client = AsyncOpenAI(
    api_key=os.environ.get("GEMINI_API_KEY") or "NOT_CONFIGURED",
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
)

atendente = Agent(
    name="Atendente E-ComShield",
    instructions=SYSTEM_PROMPT,
    tools=[classificar_intencao, consultar_pedido],
    model=OpenAIChatCompletionsModel(
        model=GEMINI_MODEL,
        openai_client=gemini_client,
    ),
    model_settings=ModelSettings(
        tool_choice="auto",
    ),
)


DB_DIR = AGENT_DIR / "data"
DB_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DB_DIR / "ecomshield_sessions.sqlite3"

async def rodar_atendimento() -> None:
    """Executa atendimento interativo com memória persistente."""

    session_id = os.environ.get(
        "ECOMSHIELD_SESSION_ID",
        "arthur-demo",
    )

    session = SQLiteSession(
        session_id=session_id,
        db_path=str(DB_PATH),
    )

    print("\n=== E-COMSHIELD | ATENDIMENTO ===")
    print(f"[SESSION] ID: {session_id}")
    print(f"[SESSION] Banco: {DB_PATH}")
    print("Digite 'sair' para encerrar.\n")

    try:
        while True:
            mensagem = input("Cliente: ").strip()

            if mensagem.lower() in {"sair", "exit", "quit"}:
                print("\nAtendimento encerrado.")
                break

            if not mensagem:
                continue

            try:
                resultado = await Runner.run(
                    atendente,
                    mensagem,
                    session=session,
                )

                print(f"\nAgente: {resultado.final_output}\n")

                with open(
                    AGENT_DIR / "conversa_demo.md",
                    "a",
                    encoding="utf-8",
                ) as arquivo:
                    arquivo.write(
                        f"**Cliente:** {mensagem}\n\n"
                        f"**Agente:** {resultado.final_output}\n\n"
                        "---\n\n"
                    )

            except Exception as exc:
                print(
                    f"\n[ERRO AGENTE] {type(exc).__name__}: {exc}\n"
                )

    finally:
        session.close()


if __name__ == "__main__":
    variaveis = [
        "GEMINI_API_KEY",
        "ECOMSHIELD_USERNAME",
        "ECOMSHIELD_PASSWORD",
    ]

    ausentes = [
        nome for nome in variaveis
        if not os.environ.get(nome)
    ]

    if ausentes:
        print(
            f"Variáveis não configuradas: {', '.join(ausentes)}",
            file=sys.stderr,
        )
        sys.exit(1)

    asyncio.run(rodar_atendimento())
