-- Limpeza do banco
--DROP TABLE IF EXISTS emprestimo, ferramenta, funcionario CASCADE;
--DROP FUNCTION IF EXISTS bloqueia_emprestimo_indisponivel() CASCADE;
--DROP FUNCTION IF EXISTS marca_ferramenta_danificada() CASCADE;

-- Criação da tabela ferramenta com o codigo como chave primária e a coluna danificada com valor padrão FALSE
CREATE TABLE ferramenta (
    codigo VARCHAR(10) PRIMARY KEY,
    nome VARCHAR(100) NOT NULL,
    categoria VARCHAR(50) NOT NULL,
    fabricante VARCHAR(50) NOT NULL,
    danificada BOOLEAN NOT NULL DEFAULT FALSE
);

-- Criação da tabela funcionário com os setores fixos e definidos, a chave primaria é a matrícula do funcionário
-- O check in serve para garantir que o setor do funcionário seja um dos cinco valores permitidos
CREATE TABLE funcionario (
    matricula INT PRIMARY KEY,
    nome VARCHAR(100) NOT NULL,
    setor VARCHAR(20) NOT NULL
        CHECK (setor IN ('Manutenção', 'Produção', 'Usinagem', 'Qualidade', 'Montagem'))
);

-- Tabela emprestimo: a retirada e a devolução ficam na mesma linha
-- Caso data_devolucao NULL = empréstimo em aberto, portanto, a ferramenta está emprestada
-- A data da devolução não pode ser anterior à data da retirada (CHECK)
CREATE TABLE emprestimo (
    id SERIAL PRIMARY KEY,
    cod_ferramenta VARCHAR(10) NOT NULL,
    mat_funcionario INT NOT NULL,
    data_retirada TIMESTAMP NOT NULL DEFAULT NOW(),
    data_devolucao TIMESTAMP,
    condicao VARCHAR(10) CHECK (condicao IN ('BOA', 'DANIFICADA')),
    observacao TEXT,
    FOREIGN KEY (cod_ferramenta) REFERENCES ferramenta (codigo),
    FOREIGN KEY (mat_funcionario) REFERENCES funcionario (matricula),
    -- A devolução não pode ser antes da retirada
    CHECK (data_devolucao IS NULL OR data_devolucao >= data_retirada),
    -- Data e condição da devolução devem vir juntas
    CHECK ((data_devolucao IS NULL AND condicao IS NULL)
        OR (data_devolucao IS NOT NULL AND condicao IS NOT NULL)),
    -- Se a ferramenta voltou danificada, a observação é obrigatória
    -- Ou a condição não é danificada, ou a observação não é nula
    CHECK (condicao <> 'DANIFICADA' OR observacao IS NOT NULL)
);

-- Criação da view com empréstimos, nomes da ferramenta, funcionário, setor etc
-- As telas de emprestimo em aberto e historico usam essa view para exibir os dados, apenas alteram o filtro
-- f. e. fu. são aliases para ferramenta, emprestimo e funcionario, respectivamente
CREATE VIEW vw_emprestimos AS
SELECT e.id, f.codigo, f.nome AS ferramenta,
       fu.matricula, fu.nome AS funcionario, fu.setor,
       e.data_retirada, e.data_devolucao, e.condicao, e.observacao
FROM emprestimo AS e
INNER JOIN ferramenta AS f ON e.cod_ferramenta = f.codigo
INNER JOIN funcionario AS fu ON e.mat_funcionario = fu.matricula;


-- Situação de cada ferramenta
-- O LEFT JOIN mantém as ferramentas que não estão emprestadas (responsável NULL)
-- o Status é calculado com base na coluna danificada e se existe um empréstimo em aberto (data_devolucao IS NULL)
CREATE VIEW vw_ferramentas AS
SELECT f.codigo, f.nome, f.categoria, f.fabricante,
       CASE
           WHEN f.danificada THEN 'DANIFICADA'
           WHEN e.id IS NOT NULL THEN 'EMPRESTADA'
           ELSE 'DISPONIVEL'
       END AS status,
       fu.matricula AS matricula_responsavel,
       fu.nome AS responsavel
FROM ferramenta AS f
LEFT JOIN emprestimo AS e ON e.cod_ferramenta = f.codigo AND e.data_devolucao IS NULL
LEFT JOIN funcionario AS fu ON e.mat_funcionario = fu.matricula;

-- Trigger BEFORE: valida a retirada antes de gravar
-- Não deixa emprestar uma ferramenta danificada ou que já está emprestada
CREATE FUNCTION bloqueia_emprestimo_indisponivel() RETURNS TRIGGER AS $$
BEGIN
-- o data devolucao é null quando a ferramenta está com empréstimo em aberto, portanto, não pode ser emprestada novamente
    IF NEW.data_devolucao IS NULL THEN
        IF EXISTS (SELECT 1 FROM ferramenta
                   WHERE codigo = NEW.cod_ferramenta AND danificada)
           OR EXISTS (SELECT 1 FROM emprestimo
                      WHERE cod_ferramenta = NEW.cod_ferramenta
                        AND data_devolucao IS NULL) THEN
            RAISE EXCEPTION 'Ferramenta indisponível!';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_emprestimo_insert
BEFORE INSERT ON emprestimo
FOR EACH ROW
EXECUTE FUNCTION bloqueia_emprestimo_indisponivel();

-- Trigger de devolução: e a devolução foi com dano, a ferramenta sai de circulação
CREATE FUNCTION marca_ferramenta_danificada() RETURNS TRIGGER AS $$
BEGIN
    IF NEW.condicao = 'DANIFICADA' THEN
        UPDATE ferramenta SET danificada = TRUE WHERE codigo = NEW.cod_ferramenta;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_emprestimo_dano
AFTER INSERT OR UPDATE ON emprestimo
FOR EACH ROW
EXECUTE FUNCTION marca_ferramenta_danificada();
