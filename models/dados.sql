/*
    Dados de preenchimento do banco de dados com ferramentas, funcionários e empréstimos.
*/

INSERT INTO ferramenta (codigo, nome, categoria, fabricante)
VALUES
    ('F0001', 'Furadeira de impacto 13 mm', 'Elétrica', 'Bosch'),
    ('F0002', 'Esmerilhadeira angular', 'Elétrica', 'Makita'),
    ('F0003', 'Parafusadeira a bateria 18V', 'Elétrica', 'DeWalt'),
    ('F0004', 'Serra tico-tico', 'Elétrica', 'Bosch'),
    ('F0005', 'Paquímetro digital 150 mm', 'Medição', 'Mitutoyo'),
    ('F0006', 'Micrômetro externo 0-25 mm', 'Medição', 'Mitutoyo'),
    ('F0007', 'Torquímetro 40-200 Nm', 'Manual', 'Gedore'),
    ('F0008', 'Jogo de chaves combinadas', 'Manual', 'Tramontina'),
    ('F0009', 'Alicate universal 8 pol', 'Manual', 'Stanley'),
    ('F0010', 'Chave de impacto pneumática', 'Pneumática', 'Stanley'),
    ('F0011', 'Lixadeira orbital', 'Elétrica', 'Makita'),
    ('F0012', 'Martelo de borracha', 'Manual', 'Tramontina');

INSERT INTO funcionario (matricula, nome, setor)
VALUES
    (1001, 'João Pereira', 'Manutenção'),
    (1002, 'Marcos Oliveira', 'Produção'),
    (1003, 'Rita Fernandes', 'Usinagem'),
    (1004, 'Paulo Andrade', 'Montagem'),
    (1005, 'Luciana Costa', 'Qualidade'),
    (1006, 'Eduardo Lima', 'Manutenção'),
    (1007, 'Fernanda Souza', 'Produção'),
    (1008, 'Carlos Mendes', 'Usinagem'),
    (1009, 'Ana Paula Rocha', 'Montagem'),
    (1010, 'Ricardo Alves', 'Qualidade'),
    (1011, 'Juliana Martins', 'Manutenção'),
    (1012, 'Bruno Santos', 'Produção'),
    (1013, 'Patrícia Lima', 'Usinagem'),
    (1014, 'Rafael Costa', 'Montagem'),
    (1015, 'Camila Oliveira', 'Qualidade'),
    (1016, 'Thiago Rodrigues', 'Manutenção'),
    (1017, 'Aline Ferreira', 'Produção'),
    (1018, 'Gustavo Almeida', 'Usinagem'),
    (1019, 'Mariana Ribeiro', 'Montagem'),
    (1020, 'Felipe Carvalho', 'Qualidade'),
    (1021, 'Eduardo Lima', 'Manutenção');

-- Empréstimos já devolvidos
-- Nesse caso, a F0003 voltou boa e a F0004 voltou danificada (o trigger a tira de circulação)
INSERT INTO emprestimo (cod_ferramenta, mat_funcionario, data_retirada, data_devolucao, condicao, observacao)
VALUES
    ('F0003', 1003, '2026-11-30 08:03:00', '2026-12-01 16:39:00', 'BOA', 'Sem problemas'),
    ('F0004', 1004, '2026-11-28 09:15:00', '2026-12-01 11:12:00', 'DANIFICADA', 'Lâmina quebrada e haste trincada');

-- Empréstimos em aberto
INSERT INTO emprestimo (cod_ferramenta, mat_funcionario, data_retirada)
VALUES
    ('F0001', 1001, '2026-12-03 08:13:00'),
    ('F0002', 1002, '2026-12-03 13:41:00'),
    ('F0005', 1005, '2026-12-04 09:02:00'),
    ('F0006', 1003, '2026-12-04 14:53:00');
