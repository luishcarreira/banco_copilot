# Manual de Compliance

## Proteção de dados
- Documentos de identificação (CPF/CNPJ) devem ser sempre exibidos mascarados.
- Dados pessoais só podem ser acessados com finalidade legítima e registrados em auditoria.

## Decisões de crédito
- Decisões de aprovação/negação de crédito exigem aprovação humana (human-in-the-loop).
- O assistente pode subsidiar a decisão com dados, mas não decidir autonomamente.

## Prevenção à lavagem de dinheiro (PLD)
- Operações atípicas devem ser sinalizadas ao setor de PLD.
- Transações acima dos limites regulatórios geram alerta automático.

## Registro de interações
- Todas as interações com o copilot são registradas em `interaction_history` para auditoria.
