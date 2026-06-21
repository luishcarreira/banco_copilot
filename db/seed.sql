-- ============================================================================
-- Banco Copilot — Dados fictícios realistas (seed)
-- ============================================================================
-- Cenário desenhado para que as perguntas de exemplo do domínio retornem dados:
--   * Clientes com exposição > R$ 1 milhão (Agro Vale, Frigorífico Sul, Têxtil ...).
--   * Clientes inadimplentes há mais de 90 dias (Sementes Boa Terra, Madeireira ...).
--   * Carteira agro relevante para o "resumo executivo da carteira agro".
-- ============================================================================

INSERT INTO customers (id, document, name, segment, relationship_manager, city, state, annual_revenue) VALUES
 (1,  '12.***.***/0001-90', 'Agro Vale Cooperativa',        'agro',      'Carla Menezes', 'Rio Verde',      'GO', 85000000.00),
 (2,  '23.***.***/0001-11', 'Frigorífico Sul S.A.',         'corporate', 'Bruno Tavares', 'Chapecó',        'SC', 240000000.00),
 (3,  '34.***.***/0001-22', 'Sementes Boa Terra Ltda',      'agro',      'Carla Menezes', 'Sorriso',        'MT', 32000000.00),
 (4,  '45.***.***/0001-33', 'Têxtil Nordeste S.A.',         'corporate', 'Diego Lima',    'Fortaleza',      'CE', 120000000.00),
 (5,  '56.***.***/0001-44', 'Madeireira Araucária Ltda',    'pme',       'Elaine Souza',  'Curitiba',       'PR', 9500000.00),
 (6,  '67.***.***/0001-55', 'Laticínios Bom Pasto',         'agro',      'Carla Menezes', 'Patos de Minas', 'MG', 18000000.00),
 (7,  '78.***.***/0001-66', 'Metalúrgica Horizonte S.A.',   'corporate', 'Bruno Tavares', 'Joinville',      'SC', 310000000.00),
 (8,  '89.***.***/0001-77', 'Padaria Pão Quente ME',        'varejo',    'Felipe Rocha',  'São Paulo',      'SP', 1200000.00),
 (9,  '90.***.***/0001-88', 'Fazenda Três Irmãos',          'agro',      'Carla Menezes', 'Barreiras',      'BA', 27000000.00),
 (10, '11.***.***/0001-99', 'Construtora Pilar Ltda',       'pme',       'Elaine Souza',  'Goiânia',        'GO', 14000000.00),
 (11, '22.***.***/0001-00', 'Distribuidora Atlântico',      'corporate', 'Diego Lima',    'Recife',         'PE', 96000000.00),
 (12, '33.***.***/0001-10', 'Cafeicultura Serra Azul',      'agro',      'Carla Menezes', 'Guaxupé',        'MG', 21000000.00);

INSERT INTO credit_operations (id, customer_id, product, contracted_amount, outstanding_balance, interest_rate, status, disbursement_date, maturity_date) VALUES
 (1,  1,  'Custeio Agrícola',        2500000.00, 1850000.00, 9.50,  'ativa',         '2024-03-15', '2026-03-15'),
 (2,  1,  'Capital de Giro',         1200000.00,  900000.00, 14.20, 'ativa',         '2024-09-01', '2025-09-01'),
 (3,  2,  'Financiamento Industrial',6000000.00, 4200000.00, 11.80, 'ativa',         '2023-11-20', '2028-11-20'),
 (4,  2,  'Capital de Giro',         3000000.00, 2100000.00, 13.90, 'ativa',         '2024-06-10', '2025-12-10'),
 (5,  3,  'Custeio Agrícola',        1800000.00, 1650000.00, 9.80,  'inadimplente',  '2023-08-01', '2025-08-01'),
 (6,  4,  'Financiamento Industrial',4500000.00, 3300000.00, 12.40, 'ativa',         '2023-05-12', '2027-05-12'),
 (7,  5,  'Capital de Giro',          900000.00,  720000.00, 16.10, 'inadimplente',  '2024-01-18', '2025-01-18'),
 (8,  6,  'Investimento Agro',       1500000.00, 1100000.00, 10.20, 'ativa',         '2024-02-25', '2029-02-25'),
 (9,  7,  'Financiamento Industrial',8000000.00, 5600000.00, 11.20, 'ativa',         '2023-10-05', '2030-10-05'),
 (10, 8,  'Microcrédito',             150000.00,   90000.00, 19.50, 'ativa',         '2024-07-01', '2025-07-01'),
 (11, 9,  'Custeio Agrícola',        2200000.00, 1950000.00, 9.60,  'ativa',         '2024-04-10', '2026-04-10'),
 (12, 10, 'Capital de Giro',         1300000.00,  500000.00, 15.30, 'renegociada',   '2023-12-01', '2025-12-01'),
 (13, 11, 'Financiamento Industrial',3500000.00, 2600000.00, 12.10, 'ativa',         '2024-01-30', '2028-01-30'),
 (14, 12, 'Investimento Agro',       1700000.00, 1250000.00, 10.40, 'ativa',         '2024-05-22', '2029-05-22'),
 (15, 3,  'Capital de Giro',          700000.00,  680000.00, 15.80, 'inadimplente',  '2024-02-01', '2025-02-01');

INSERT INTO risk_analysis (id, customer_id, rating, probability_of_default, exposure_at_default, loss_given_default, analysis_date) VALUES
 (1,  1,  'A',  0.0150, 2750000.00, 0.40, '2025-05-31'),
 (2,  2,  'AA', 0.0080, 6300000.00, 0.35, '2025-05-31'),
 (3,  3,  'D',  0.1800, 2330000.00, 0.55, '2025-05-31'),
 (4,  4,  'B',  0.0320, 3300000.00, 0.45, '2025-05-31'),
 (5,  5,  'E',  0.2600, 720000.00,  0.60, '2025-05-31'),
 (6,  6,  'A',  0.0190, 1100000.00, 0.40, '2025-05-31'),
 (7,  7,  'AA', 0.0070, 5600000.00, 0.30, '2025-05-31'),
 (8,  8,  'C',  0.0900, 90000.00,   0.50, '2025-05-31'),
 (9,  9,  'B',  0.0280, 1950000.00, 0.45, '2025-05-31'),
 (10, 10, 'C',  0.0850, 500000.00,  0.50, '2025-05-31'),
 (11, 11, 'A',  0.0210, 2600000.00, 0.40, '2025-05-31'),
 (12, 12, 'B',  0.0300, 1250000.00, 0.45, '2025-05-31');

-- Parcelas vencidas. Algumas com mais de 90 dias de atraso (clientes 3 e 5).
INSERT INTO overdue_installments (id, operation_id, customer_id, due_date, amount, days_overdue) VALUES
 (1, 5,  3, '2025-02-15', 220000.00, 122),
 (2, 5,  3, '2025-03-15', 220000.00,  93),
 (3, 15, 3, '2025-03-01', 110000.00, 107),
 (4, 7,  5, '2025-01-20', 180000.00, 148),
 (5, 7,  5, '2025-04-20', 180000.00,  57),
 (6, 12, 10,'2025-05-01',  85000.00,  46);

INSERT INTO contracts (id, operation_id, customer_id, contract_code, signed_at, document_url) VALUES
 (1, 1,  1,  'CT-2024-0001', '2024-03-15', 'https://docs.banco.local/CT-2024-0001.pdf'),
 (2, 3,  2,  'CT-2023-0145', '2023-11-20', 'https://docs.banco.local/CT-2023-0145.pdf'),
 (3, 5,  3,  'CT-2023-0099', '2023-08-01', 'https://docs.banco.local/CT-2023-0099.pdf'),
 (4, 9,  7,  'CT-2023-0210', '2023-10-05', 'https://docs.banco.local/CT-2023-0210.pdf'),
 (5, 11, 9,  'CT-2024-0066', '2024-04-10', 'https://docs.banco.local/CT-2024-0066.pdf');

INSERT INTO interaction_history (id, customer_id, channel, question, answer, intent) VALUES
 (1, 1, 'copilot', 'Qual a exposição atual da Agro Vale?', 'Exposição total de R$ 2,75 mi em 2 operações.', 'credit_exposure'),
 (2, 3, 'copilot', 'O cliente está inadimplente?', 'Sim, com parcelas vencidas há mais de 90 dias.', 'overdue_customers');

-- Sincroniza as sequences com os IDs inseridos manualmente.
SELECT setval('customers_id_seq',            (SELECT MAX(id) FROM customers));
SELECT setval('credit_operations_id_seq',    (SELECT MAX(id) FROM credit_operations));
SELECT setval('risk_analysis_id_seq',        (SELECT MAX(id) FROM risk_analysis));
SELECT setval('overdue_installments_id_seq', (SELECT MAX(id) FROM overdue_installments));
SELECT setval('contracts_id_seq',            (SELECT MAX(id) FROM contracts));
SELECT setval('interaction_history_id_seq',  (SELECT MAX(id) FROM interaction_history));
