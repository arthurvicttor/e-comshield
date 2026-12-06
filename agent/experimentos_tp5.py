import asyncio

from agents import Agent, ModelSettings, OpenAIChatCompletionsModel, Runner

from run_agent import (
    GEMINI_MODEL,
    atendente,
    classificar_intencao,
    consultar_pedido,
    gemini_client,
)


modelo = OpenAIChatCompletionsModel(
    model=GEMINI_MODEL,
    openai_client=gemini_client,
)


def criar_agente(modo: str) -> Agent:
    if modo == "1":
        # Configuração padrão: usa automaticamente as ferramentas necessárias.
        return atendente

    if modo == "2":
        # Demonstra a interrupção após a primeira ferramenta.
        return Agent(
            name="Experimento Stop On First Tool",
            instructions=(
                "You are a customer service assistant. "
                "Use classificar_intencao to classify the customer's message. "
                "Do not call any other tool."
            ),
            tools=[classificar_intencao],
            model=modelo,
            tool_use_behavior="stop_on_first_tool",
        )

    if modo == "3":
        # Força a execução do classificador.
        return Agent(
            name="Experimento Tool Choice Classifier",
            instructions="Classify the customer's message using the available tool.",
            tools=[classificar_intencao, consultar_pedido],
            model=modelo,
            model_settings=ModelSettings(
            tool_choice="classificar_intencao"
            ),
            tool_use_behavior="stop_on_first_tool",
        )

    if modo == "4":
        # Força a execução da consulta de pedido.
        return Agent(
            name="Experimento Tool Choice Order",
            instructions="Consult the requested order using the available tool.",
            tools=[classificar_intencao, consultar_pedido],
            model=modelo,
            model_settings=ModelSettings(
                tool_choice="consultar_pedido"
            ),
        )

    raise ValueError("Modo inválido.")


async def main() -> None:
    print("\n=== E-COMSHIELD | EXPERIMENTOS TP5 ===")
    print("1 - Comportamento padrão (auto)")
    print("2 - stop_on_first_tool")
    print("3 - Forçar classificar_intencao")
    print("4 - Forçar consultar_pedido")

    modo = input("\nEscolha o experimento: ").strip()

    agente = criar_agente(modo)

    mensagem = input("Mensagem para o agente: ").strip()

    if not mensagem:
        print("Mensagem vazia.")
        return

    print("\n[EXPERIMENTO] Executando...\n")

    resultado = await Runner.run(agente, mensagem)

    print("\n=== RESULTADO ===")
    print(resultado.final_output)


if __name__ == "__main__":
    asyncio.run(main())
