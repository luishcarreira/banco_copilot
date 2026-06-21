# FAQ Operacional

**O que é exposição de um cliente?**
É a soma dos saldos devedores (outstanding balance) de todas as operações de crédito ativas
do cliente.

**Como o copilot identifica clientes inadimplentes há mais de 90 dias?**
Consultando as parcelas vencidas (`overdue_installments`) e agregando por cliente aqueles
cujo maior atraso (`days_overdue`) é superior a 90.

**Como é calculada a perda esperada da carteira?**
Pela fórmula EL = Σ (PD × LGD × EAD), somando a contribuição de cada cliente analisado.

**O copilot pode aprovar crédito?**
Não. Decisões de crédito exigem aprovação humana; o copilot apenas fornece dados e análises.

**Como obtenho um relatório consolidado?**
Use o endpoint `POST /copilot/report` (opcionalmente informando o segmento da carteira).
