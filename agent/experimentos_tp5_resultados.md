# Resultados — `experimentos_tp5.py` (TP5, item 3)

Execução real dos 4 modos definidos em `agent/experimentos_tp5.py`, contra o backend real (`backend/`) com o
usuário de teste `user2` (dono do pedido `id=1`). Mesma mensagem nos modos 1–3 ("Where is my order? The id is
1."); no modo 4 uma mensagem sem relação com pedidos, de propósito (ver nota abaixo).

## Modo 1 — comportamento padrão (`tool_choice="auto"`, sem `stop_on_first_tool`)

```
[AUTH] JWT obtido com sucesso
[CLASSIFY] HTTP 200 | intent=track_order | confidence=0.8872 | model=svm_linear
[ORDER] HTTP 200 | id=1 | status=pending

RESULTADO:
Your order (ID: 1) for the "Produto de teste" is currently pending. Please let me know if you need any
further assistance with your purchase.
```
O agente decide sozinho chamar as duas ferramentas em sequência (`classificar_intencao` → `consultar_pedido`) e
depois escreve uma resposta final em linguagem natural combinando as duas saídas.

## Modo 2 — `tool_use_behavior="stop_on_first_tool"` (só `classificar_intencao` disponível)

```
[AUTH] JWT obtido com sucesso
[CLASSIFY] HTTP 200 | intent=track_order | confidence=0.8872 | model=svm_linear

RESULTADO:
intent=track_order confidence=0.8871587232509519 model_version=svm_linear
```
**Diferença:** o ciclo é encerrado **imediatamente** após a primeira ferramenta executar — o `final_output` é o
retorno *bruto* da função (`classificar_intencao`), sem nenhuma reescrita em linguagem natural pelo modelo.
Mesmo o agente "sabendo" que a mensagem fala de um pedido, ele nunca chega a chamar `consultar_pedido` nem a
gerar uma resposta como no modo 1 — `stop_on_first_tool` corta o ciclo de raciocínio ali.

## Modo 3 — `tool_choice="classificar_intencao"` + `stop_on_first_tool` (as duas ferramentas disponíveis)

```
[AUTH] JWT obtido com sucesso
[CLASSIFY] HTTP 200 | intent=track_order | confidence=0.8872 | model=svm_linear

RESULTADO:
intent=track_order confidence=0.8871587232509519 model_version=svm_linear
```
**Diferença:** mesmo com `consultar_pedido` disponível e a mensagem citando um número de pedido,
`tool_choice="classificar_intencao"` força o modelo a chamar especificamente essa ferramenta — ele nem
considera a outra. Resultado idêntico ao modo 2 porque aqui as duas restrições (`tool_choice` forçado +
`stop_on_first_tool`) agem juntas.

## Modo 4 — `tool_choice="consultar_pedido"` (sem `stop_on_first_tool`), mensagem sem número de pedido

Mensagem usada de propósito: **"I cannot access my account, please help."** — não fala de pedido nenhum.

```
(nenhum log de [AUTH]/[CLASSIFY]/[ORDER])

RESULTADO:
It looks like you're having trouble accessing your account. Since I need your account or order information
to look into specific issues, could you please tell me a bit more about what's happening when you try to
log in?

If you are trying to check on an order, please provide a valid positive order number so I can assist you
better!
```
**Achado inesperado, e por isso documentado:** `tool_choice="consultar_pedido"` obriga o agente a usar *essa*
ferramenta (e nenhuma outra), mas **não obriga a chamá-la de fato** quando falta o argumento obrigatório
(`order_id`) — como a mensagem do cliente não trazia nenhum número de pedido, o modelo preferiu pedir a
informação em texto a inventar um ID só para satisfazer a ferramenta forçada. Nenhum log de `[AUTH]`/`[ORDER]`
aparece, confirmando que `consultar_pedido` não chegou a ser executada. Ou seja: `tool_choice` restringe *qual*
ferramenta pode ser usada, mas o modelo ainda decide *se* tem informação suficiente para chamá-la — é uma
proteção útil contra chamadas com parâmetros inventados.

## Resumo comparativo

| Modo | `tool_choice` | `stop_on_first_tool` | O que muda |
|---|---|---|---|
| 1 (padrão) | `auto` | não | o modelo encadeia as ferramentas que achar necessárias e escreve a resposta final |
| 2 | `auto` (só 1 ferramenta disponível) | sim | para no retorno bruto da 1ª ferramenta chamada, sem resposta em linguagem natural |
| 3 | forçado para `classificar_intencao` | sim | ignora a outra ferramenta mesmo quando relevante; some efeito do modo 2 |
| 4 | forçado para `consultar_pedido` | não | só chama se tiver o `order_id`; sem ele, responde em texto pedindo o dado, sem inventar |

## Uso de IA
Este documento foi redigido com apoio de IA (Claude), a partir da execução real dos 4 modos de
`experimentos_tp5.py` contra o backend local. As saídas, os logs e a leitura do "achado inesperado" do modo 4
foram conferidos por mim ao rodar os experimentos.
