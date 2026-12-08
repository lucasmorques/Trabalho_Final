#Cada tela lista (GET) e executa suas ações (POST, campo "acao").
#   /    empréstimos em aberto <----operação de empréstimo e devolução
#   /ferramentas   cadastro, edição e exclusão de ferramentas
#   /funcionarios  cadastro, edição e exclusão de funcionários
#   /historico     consulta de todos os empréstimos
import os
import secrets
from datetime import date, datetime

import psycopg
from psycopg import errors as pgerr
from psycopg.rows import dict_row
from dotenv import find_dotenv, load_dotenv
from flask import (Flask, abort, flash, g, redirect, render_template, request, session, url_for)

# lê o .env quando rodando fora do Docker
load_dotenv(find_dotenv())  

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "524163")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

#lista do CHECK da tabela funcionario
SETORES = ["Manutenção", "Produção", "Usinagem", "Qualidade", "Montagem"]
STATUS = ["DISPONIVEL", "EMPRESTADA", "DANIFICADA"]

# Erros do banco
ERROS_NEGOCIO = (pgerr.IntegrityError, pgerr.RaiseException, pgerr.DataError)



# Conexão com o banco

def conninfo():
    return dict(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5435"),
        dbname=os.getenv("DB_NAME") or os.getenv("POSTGRES_DB", "almoxarifado"),
        user=os.getenv("DB_USER") or os.getenv("POSTGRES_USER", "almox_user"),
        password=os.getenv("DB_PASSWORD") or os.getenv("POSTGRES_PASSWORD", ""),
        connect_timeout=3,
    )


def get_db():
    """Uma conexão por requisição."""
    if "db" not in g:
        g.db = psycopg.connect(**conninfo(), row_factory=dict_row)
    return g.db


@app.teardown_appcontext
def fechar_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, params=None, one=False):
    """SELECT: devolve as linhas (ou só a primeira, com one=True)."""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone() if one else cur.fetchall()


def execute(sql, params=None):
    """INSERT, UPDATE, DELETE: confirma (commit) ou desfaz (rollback) em caso de erro."""
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone() if cur.description else None
        db.commit()
        return row
    except psycopg.Error:
        db.rollback()
        raise


def mensagem_erro(e):
    """Mensagem curta para os erros de regra do banco."""
    if isinstance(e, pgerr.RaiseException):         
        return e.diag.message_primary
    if isinstance(e, pgerr.UniqueViolation):
        return "Já existe um registro com esse código ou matrícula."
    if isinstance(e, pgerr.ForeignKeyViolation):
        return "Não é possível excluir: o item possui empréstimos."
    return "Dados inválidos."


def tentar(sql, params, mensagem_ok):
    """Executa o comando, avisa o usuário e devolve True/False."""
    try:
        execute(sql, params)
        flash(mensagem_ok, "ok")
        return True
    except ERROS_NEGOCIO as e:
        flash(mensagem_erro(e), "erro")
        return False


def campos(*nomes):
    """Lê os campos do formulário já sem espaços nas pontas."""
    return {n: request.form.get(n, "").strip() for n in nomes}



# Falha de conexão com o banco 

@app.errorhandler(psycopg.OperationalError)
@app.errorhandler(psycopg.InterfaceError)
def erro_conexao(e):
    app.logger.error("Falha de conexão com o banco: %s", e)
    ci = conninfo()
    return render_template("erro_conexao.html", host=ci["host"], porta=ci["port"],
                           banco=ci["dbname"], detalhe=str(e).strip()), 503



# CSRF nos formulários

@app.before_request
def proteger_csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    if request.method == "POST":
        if not secrets.compare_digest(request.form.get("csrf", ""), session["csrf"]):
            abort(400)


@app.context_processor
def contexto():
    return dict(csrf_token=session.get("csrf", ""))


@app.template_filter("dt")
def filtro_dt(v):
    if isinstance(v, datetime):
        return v.strftime("%d/%m/%Y %H:%M")
    if isinstance(v, date):
        return v.strftime("%d/%m/%Y")
    return v or "-"



# Empréstimos em aberto (tela inicial): novo empréstimo e devolução

@app.route("/", methods=["GET", "POST"])
def emprestimos():
    if request.method == "POST":
        acao = request.form.get("acao")
        if acao == "emprestar":
            d = campos("cod_ferramenta", "mat_funcionario")
            if not all(d.values()):
                flash("Selecione a ferramenta e o funcionário.", "erro")
            else:
                tentar("INSERT INTO emprestimo (cod_ferramenta, mat_funcionario) "
                       "VALUES (%(cod_ferramenta)s, %(mat_funcionario)s)",
                       d, "Empréstimo registrado.")
        elif acao == "devolver":
            devolver(request.form.get("id", ""))
        return redirect(url_for("emprestimos"))

    itens = query("SELECT * FROM vw_emprestimos WHERE data_devolucao IS NULL "
                  "ORDER BY data_retirada")
    
    resumo = {r["status"]: r["total"] for r in query(
        "SELECT status, COUNT(*) AS total FROM vw_ferramentas GROUP BY status")}
    return render_template(
        "emprestimos.html", itens=itens, resumo=resumo,
        ferramentas=query("SELECT codigo, nome FROM vw_ferramentas "
                          "WHERE status = 'DISPONIVEL' ORDER BY codigo"),
        funcionarios=query("SELECT matricula, nome FROM funcionario ORDER BY nome"),
        sel_ferramenta=request.args.get("ferramenta"))


def devolver(id_):
    d = campos("condicao", "observacao")
    if d["condicao"] not in ("BOA", "DANIFICADA") or (
            d["condicao"] == "DANIFICADA" and not d["observacao"]):
        flash("Informe a condição e, se danificada, a observação.", "erro")
        return
    try:
        row = execute(
            "UPDATE emprestimo SET data_devolucao = NOW(), condicao = %s, observacao = %s "
            "WHERE id = %s AND data_devolucao IS NULL RETURNING id",
            (d["condicao"], d["observacao"] or None, id_))
        if row:
            flash("Devolução registrada.", "ok")
        else:
            flash("Este empréstimo já foi devolvido.", "erro")
    except ERROS_NEGOCIO as e:
        flash(mensagem_erro(e), "erro")



# Ferramentas- lista com filtro e formulário de cadastro/edição

@app.route("/ferramentas", methods=["GET", "POST"])
def ferramentas():
    form, editando = {}, False

    if request.method == "POST":
        acao = request.form.get("acao")
        d = campos("codigo", "nome", "categoria", "fabricante")
        if acao == "excluir":
            tentar("DELETE FROM ferramenta WHERE codigo = %(codigo)s", d,
                   "Ferramenta excluída.")
            return redirect(url_for("ferramentas"))
        editando = acao == "atualizar"
        if not all(d.values()):
            flash("Preencha todos os campos.", "erro")
        elif editando and tentar(
                "UPDATE ferramenta SET nome = %(nome)s, categoria = %(categoria)s, "
                "fabricante = %(fabricante)s WHERE codigo = %(codigo)s",
                d, "Ferramenta atualizada."):
            return redirect(url_for("ferramentas"))
        elif not editando and tentar(
                "INSERT INTO ferramenta (codigo, nome, categoria, fabricante) "
                "VALUES (%(codigo)s, %(nome)s, %(categoria)s, %(fabricante)s)",
                d, "Ferramenta cadastrada."):
            return redirect(url_for("ferramentas"))
        form = d 

    elif request.args.get("editar"):
        form = query("SELECT * FROM ferramenta WHERE codigo = %s",
                     (request.args["editar"],), one=True)
        if not form:
            abort(404)
        editando = True

    # Listagem com filtros
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    cond, params = [], {}
    if q:
        cond.append("(nome ILIKE %(q)s OR codigo ILIKE %(q)s OR categoria ILIKE %(q)s "
                    "OR fabricante ILIKE %(q)s)")
        params["q"] = f"%{q}%"
    if status in STATUS:
        cond.append("status = %(status)s")
        params["status"] = status
    sql = "SELECT * FROM vw_ferramentas"
    if cond:
        sql += " WHERE " + " AND ".join(cond)
    sql += " ORDER BY codigo"

    # Categorias e fabricantes já usados 
    cats = query("SELECT DISTINCT categoria AS v FROM ferramenta ORDER BY categoria")
    fabs = query("SELECT DISTINCT fabricante AS v FROM ferramenta ORDER BY fabricante")
    return render_template("ferramentas.html", itens=query(sql, params), q=q,
                           status=status, status_opcoes=STATUS, form=form,
                           editando=editando, cats=cats, fabs=fabs)



# Funcionários: lista com busca e formulário de cadastro/edição

@app.route("/funcionarios", methods=["GET", "POST"])
def funcionarios():
    form, editando = {}, False

    if request.method == "POST":
        acao = request.form.get("acao")
        d = campos("matricula", "nome", "setor")
        if not d["matricula"].isdigit():
            d["matricula"] = ""
        if acao == "excluir":
            tentar("DELETE FROM funcionario WHERE matricula = %(matricula)s", d,
                   "Funcionário excluído.")
            return redirect(url_for("funcionarios"))
        editando = acao == "atualizar"
        if not d["matricula"] or not d["nome"] or d["setor"] not in SETORES:
            flash("Preencha todos os campos.", "erro")
        elif editando and tentar(
                "UPDATE funcionario SET nome = %(nome)s, setor = %(setor)s "
                "WHERE matricula = %(matricula)s", d, "Funcionário atualizado."):
            return redirect(url_for("funcionarios"))
        elif not editando and tentar(
                "INSERT INTO funcionario (matricula, nome, setor) "
                "VALUES (%(matricula)s, %(nome)s, %(setor)s)", d, "Funcionário cadastrado."):
            return redirect(url_for("funcionarios"))
        form = d 

    elif request.args.get("editar", "").isdigit():
        form = query("SELECT matricula, nome, setor FROM funcionario WHERE matricula = %s",
                     (int(request.args["editar"]),), one=True)
        if not form:
            abort(404)
        editando = True

    q = request.args.get("q", "").strip()
    sql = "SELECT matricula, nome, setor FROM funcionario"
    params = {}
    if q:
        sql += " WHERE nome ILIKE %(q)s OR CAST(matricula AS TEXT) LIKE %(q)s OR setor ILIKE %(q)s"
        params["q"] = f"%{q}%"
    sql += " ORDER BY nome"
    return render_template("funcionarios.html", itens=query(sql, params), q=q,
                           form=form, editando=editando, setores=SETORES)



# Histórico

def data_ou_none(texto):
    try:
        return date.fromisoformat(texto)
    except ValueError:
        return None


@app.route("/historico")
def historico():
    f = {k: request.args.get(k, "").strip()
         for k in ("ferramenta", "funcionario", "situacao", "de", "ate")}
    cond, params = [], {}
    if f["ferramenta"]:
        cond.append("(codigo ILIKE %(fer)s OR ferramenta ILIKE %(fer)s)")
        params["fer"] = f"%{f['ferramenta']}%"
    if f["funcionario"]:
        cond.append("(CAST(matricula AS TEXT) LIKE %(fun)s OR funcionario ILIKE %(fun)s)")
        params["fun"] = f"%{f['funcionario']}%"
    if f["situacao"] == "ABERTO":
        cond.append("data_devolucao IS NULL")
    elif f["situacao"] == "DEVOLVIDO":
        cond.append("data_devolucao IS NOT NULL")
    de, ate = data_ou_none(f["de"]), data_ou_none(f["ate"])
    if de:
        cond.append("data_retirada >= %(de)s")
        params["de"] = de
    if ate:
        cond.append("data_retirada < CAST(%(ate)s AS DATE) + 1")
        params["ate"] = ate
    sql = "SELECT * FROM vw_emprestimos"
    if cond:
        sql += " WHERE " + " AND ".join(cond)
    sql += " ORDER BY data_retirada DESC LIMIT 500"
    return render_template("historico.html", itens=query(sql, params), f=f)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", "8000")),
            debug=os.getenv("FLASK_DEBUG") == "1")
