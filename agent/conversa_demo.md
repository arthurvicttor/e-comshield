> Evidência de memória persistente (TP5, item 1): as duas primeiras trocas abaixo vieram de uma execução
> (`python run_agent.py`); o programa foi encerrado ("sair") e **reaberto num processo novo** para a terceira
> troca. O agente respondeu corretamente qual era "o primeiro pedido" sem o número ser repetido na mensagem —
> só foi possível porque o `SQLiteSession` (mesmo `session_id`, arquivo `agent/data/ecomshield_sessions.sqlite3`)
> manteve o histórico entre os dois processos.

**Cliente:** Hi, my order hasn't arrived yet, where is it? My order id is 1.

**Agente:** Your order (ID: 1) for "Produto de teste" currently has a status of "pending". Please allow some additional time for processing and shipping. Let me know if you need any further assistance!

---

**Cliente:** What about order 999?

**Agente:** Order 999 was not found in our system. Please double-check the order ID and try again, or let me know if you need further assistance.

---

**Cliente:** What was the status of the first order I asked you about earlier?

**Agente:** The status of your first order (ID: 1) for "Produto de teste" is currently pending. Let me know if you need help with anything else!

---

