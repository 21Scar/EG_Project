"""
studylang: ferramenta de linha de comandos para a StudyLang.

    python studylang.py verificar  FICHEIRO               sintaxe + gramática de atributos (Parte I)
    python studylang.py analisar   FICHEIRO [--md|--json]  análise estática e diagnósticos
    python studylang.py grafos     FICHEIRO [-o PASTA]     AST, CFG, DFG e PDG (DOT + visualizador HTML)
    python studylang.py otimizar   FICHEIRO [-o SAIDA]     propagação de constantes, ramos e código morto
    python studylang.py planificar FICHEIRO [--agregar]    plano desenrolado, só com STUDY constantes
    python studylang.py exportar   FICHEIRO [--formato md|csv|json]
    python studylang.py relatorio  FICHEIRO [-o PASTA]     página HTML com tudo (para demonstração)

    python studylang.py diagnosticar FICHEIRO|-   todos os diagnósticos em JSON (usado pela extensão VS Code)
    python studylang.py exemplos       verificador da Parte I sobre os exemplos
    python studylang.py metricas       métricas da gramática (NB07)
    python studylang.py grafos-todos   todos os grafos (gramática, AG, exemplos) em resultados/grafos/

Arquitetura (cada componente usa o anterior):
    parte1/gramatica.lark                   gramática LALR(1)
    parte1/verificador.py                   parser + gramática de atributos (P1-P11)
    parte2/representacoes_intermedias.py    nomes, CFG, blocos básicos, DFG, PDG, fatias
    parte2/analise_estatica.py              intervalos, avaliação exata, diagnósticos
    parte2/transformacoes.py                pretty-printer, otimização, planificação, exportação
    parte2/visualizacao.py                  desenho dos grafos (DOT e HTML)
    studylang.py                            esta interface
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

from lark.exceptions import UnexpectedCharacters, UnexpectedInput, UnexpectedToken

from parte2 import analise_estatica as analise
from parte2 import representacoes_intermedias as ir
from parte2 import transformacoes as T
from parte2 import visualizacao as grafos

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RESULTADOS = Path(__file__).resolve().parent / "resultados"

LEVEL_MARK = {"erro": "✖", "aviso": "⚠", "info": "ℹ"}

# nomes legíveis para os terminais anónimos do Lark nas mensagens de erro
TERMINAL_NAMES = {"LBRACE": "{", "RBRACE": "}", "LPAR": "(", "RPAR": ")", "LSQB": "[", "RSQB": "]",
                  "COMMA": ",", "EQUAL": "=", "DOT": ".", "PLUS": "+", "MINUS": "-", "STAR": "*",
                  "SLASH": "/", "ID": "identificador", "STRING": "texto entre aspas", "INT": "número",
                  "REL_OP": "operador relacional", "$END": "fim do ficheiro"}


class SyntaxProblem(Exception):
    pass


def load(path):
    p = Path(path)
    source = p.read_text(encoding="utf-8")
    try:
        return ir.Program(p.stem, source)
    except UnexpectedInput as e:
        raise SyntaxProblem(syntax_message(e, source)) from None


def syntax_message(e, source):
    """Mensagem de erro sintático com a linha e os tokens esperados (melhoria da Parte I)."""
    d = syntax_diagnostic(e, source)
    msg = f"erro sintático na linha {d['line']}, coluna {d['column']}: {d['message']}"
    lines = source.splitlines()
    if 0 < d["line"] <= len(lines):
        msg += f"\n    {lines[d['line'] - 1]}\n    {' ' * (d['column'] - 1)}^"
    return msg


# --------------------------------------------------------------------------
# Diagnósticos estruturados para editores (NB09): mensagem, intervalo, fase, código, gravidade
# --------------------------------------------------------------------------
SEVERITY = {"erro": "error", "aviso": "warning", "info": "information"}


def record(message, span, phase, code, severity="error"):
    """Linhas e colunas começam em 1; o fim é exclusivo (convenção do Lark)."""
    line, column, end_line, end_column = span
    return {"message": message, "line": line, "column": column, "end_line": end_line,
            "end_column": end_column, "phase": phase, "code": code, "severity": severity}


def syntax_diagnostic(e, source):
    if isinstance(e, UnexpectedCharacters):
        char, line = source[e.pos_in_stream], source.split("\n")[e.line - 1].rstrip()
        msg, code, end = f"carácter inesperado '{char}'", "unexpected-character", e.column + 1
        if char == '"':
            msg, code, end = "texto entre aspas por fechar", "unterminated-string", len(line) + 1
        elif char.isdigit():
            word = re.match(r"\w+", line[e.column - 1:]).group()
            msg, code, end = f"número mal formado '{word}'", "malformed-number", e.column + len(word)
        return record(msg, (e.line, e.column, e.line, end), "lexical", code)
    tok = e.token
    if tok.type == "$END":
        text = source.rstrip()                   # aponta para o fim do que está escrito
        line, col = text.count("\n") + 1, len(text.rsplit("\n", 1)[-1]) + 1
        msg, span, code = "fim do ficheiro inesperado", (line, col, line, col), "unexpected-end"
    else:
        msg, code = f"encontrado '{tok}'", "unexpected-token"
        span = (tok.line, tok.column, tok.end_line, tok.end_column)
    # accepts são os tokens realmente possíveis; expected inclui outros, por o LALR juntar estados
    exp = sorted(TERMINAL_NAMES.get(t, t) for t in (e.accepts or e.expected))
    if exp:
        msg += "; esperado: " + ", ".join(exp)
    return record(msg, span, "syntactic", code)


def diagnose(source):
    """Todos os diagnósticos de um programa: sintaxe, gramática de atributos e análise estática."""
    try:
        P = ir.Program("editor", source)
    except UnexpectedInput as e:
        return [syntax_diagnostic(e, source)]
    lines, out = source.split("\n"), []
    for level, pos, code, msg in analise.diagnostics(P):
        span = (int(pos), pos.column, pos.end_line, pos.end_column)
        if pos.end_line > pos:                   # IF, FOR EACH e PLAN: só a primeira linha
            span = (int(pos), pos.column, int(pos), len(lines[pos - 1].rstrip()) + 1)
        semantic = code == "AG"
        out.append(record(msg, span, "semantic" if semantic else "static-analysis",
                          pos.code if semantic else code, SEVERITY[level]))
    return out


def print_diagnostics(diags):
    for lvl, ln, code, msg in diags:
        print(f"  {LEVEL_MARK[lvl]} {lvl:5} l.{ln:<3} [{code}] {msg}")


# --------------------------------------------------------------------------
# Comandos
# --------------------------------------------------------------------------
def cmd_diagnosticar(a):
    """Usado pela extensão VS Code; com '-' lê o programa do stdin (texto ainda não guardado)."""
    data = sys.stdin.buffer.read() if a.ficheiro == "-" else Path(a.ficheiro).read_bytes()
    print(json.dumps(diagnose(data.decode("utf-8").replace("\r\n", "\n")), ensure_ascii=False, indent=2))
    return 0


def cmd_verificar(a):
    P = load(a.ficheiro)
    if P.valid:
        print(f"{a.ficheiro}: OK, sintaxe e semântica válidas")
        return 0
    print(f"{a.ficheiro}: {len(P.errors)} erro(s) semântico(s)")
    for ln, msg in P.errors:
        print(f"  ✖ l.{ln}: {msg}")
    return 1


def cmd_analisar(a):
    P = load(a.ficheiro)
    if not P.valid:
        print_diagnostics(analise.diagnostics(P))
        print("(a análise de fluxo só é feita sobre programas sem erros semânticos)")
        return 1
    R = analise.analyse(P)
    diags = analise.diagnostics(P, R)
    if a.md:
        print("\n".join(analise.report_md(P, R)))
    elif a.json:
        ex, iv = R["interp"]["exact"], R["interp"]["interval"]
        print(json.dumps({
            "programa": a.ficheiro, "recurso": P.limit, "horas_exatas": ex.hours[0],
            "horas_intervalo": list(iv.hours), "horas_minimas_ag": R["min_hours"],
            "horas_por_uc": dict(ex.per_uc),
            "cfg": {k: R["cfg"][k] for k in ("blocks", "edges", "cyclomatic", "paths", "depth", "max_exec")},
            "dependencias": {"fluxo": len(R["deps"]["du"]), "anti": len(R["deps"]["anti"]),
                             "saida": len(R["deps"]["output"])},
            "diagnosticos": [{"nivel": l, "linha": n, "codigo": c, "mensagem": m} for l, n, c, m in diags],
        }, ensure_ascii=False, indent=2))
    else:
        ex, iv, c = R["interp"]["exact"], R["interp"]["interval"], R["cfg"]
        print(f"{a.ficheiro}: {P.student} ({P.level}), {len(P.ucs)} UC(s), RESOURCE TIME = {P.limit}")
        print(f"  CFG: {c['blocks']} blocos básicos, V(G) = {c['cyclomatic']}, {c['paths']} caminhos, "
              f"aninhamento {c['depth']}, termina em ≤ {c['max_exec']} execuções")
        print(f"  Dependências: {len(R['deps']['du'])} de fluxo, {len(R['deps']['anti'])} anti, "
              f"{len(R['deps']['output'])} de saída")
        print(f"  Horas: AG ≥ {R['min_hours']} | intervalos {analise.fmt_iv(iv.hours)} | "
              f"exatas {analise.fmt_iv(ex.hours)}  ->  {analise.verdict(ex.hours, P.limit)}")
        print("  Por UC: " + ", ".join(f"{k} {v} h" if abs(v) != analise.INF else f"{k} (indefinidas)" for k, v in ex.per_uc.items()))
        print(f"  Diagnósticos ({len(diags)}):")
        print_diagnostics(diags)
    return 1 if any(d[0] == "erro" for d in diags) else 0


def cmd_grafos(a):
    P = load(a.ficheiro)
    if not P.valid:
        print("o programa tem erros semânticos; corrija-os primeiro (python studylang.py verificar)")
        return 1
    out = Path(a.o or RESULTADOS / "grafos" / P.name)
    grafos.GRAPHS.clear()
    grafos.program_graphs(P, analise.analyse(P), P.name)
    rendered = grafos.write_graphs(out, grafos.GRAPHS)
    grafos.write_viewer(out / "index.html", grafos.GRAPHS, f"StudyLang: grafos de {P.name}")
    print(f"{len(grafos.GRAPHS)} grafos em {out}/ ({'DOT, SVG e PNG' if rendered else 'DOT'}); "
          f"abra {out / 'index.html'} no browser")
    return 0


def _write_or_print(text, out):
    if out:
        Path(out).write_text(text, encoding="utf-8")
        print(f"escrito em {out}")
    else:
        print(text, end="")
        sys.stdout.flush()


def cmd_otimizar(a):
    P = load(a.ficheiro)
    new, log, rounds = T.optimize(P.source)
    same = T.meaning(P.source) == T.meaning(new)
    _write_or_print(new, a.o)
    print(f"\n// {len(log)} alteração(ões) em {rounds} ronda(s); mesmo plano: {'sim' if same else 'NÃO'}",
          file=sys.stderr)
    for line in log:
        print("//   " + line, file=sys.stderr)
    return 0 if same else 2


def cmd_planificar(a):
    P = load(a.ficheiro)
    new = T.flatten(P.source, aggregate=a.agregar)
    _write_or_print(new, a.o)
    after = ir.Program("planificado", new)
    n = sum(1 for line in new.splitlines() if line.strip().startswith("STUDY"))
    # No plano planificado as horas são constantes, por isso a P11 da AG passa a ser exata.
    print(f"\n// plano planificado: {n} sessões; verificação da AG sobre o resultado: "
          + ("OK" if after.valid else "; ".join(m for _, m in after.errors)), file=sys.stderr)
    return 0 if after.valid else 1


def cmd_exportar(a):
    P = load(a.ficheiro)
    _write_or_print(T.export(P.source, a.formato), a.o)
    return 0


def cmd_relatorio(a):
    P = load(a.ficheiro)
    out = Path(a.o or RESULTADOS / "relatorios" / P.name)
    out.mkdir(parents=True, exist_ok=True)
    e = html.escape
    parts = [f"<h2>Programa</h2><p><b>{e(P.student)}</b> ({P.level}), {len(P.ucs)} UC(s), "
             f"RESOURCE TIME = {P.limit}</p><pre>{e(P.source)}</pre>"]
    diags = analise.diagnostics(P)
    rows = "".join(f"<tr><td class='{l}'>{l}</td><td>{n}</td><td>{c}</td><td>{e(m)}</td></tr>"
                   for l, n, c, m in diags)
    parts.append("<h2>Diagnósticos</h2>" + (f"<table><tr><th>Nível</th><th>Linha</th><th>Código</th>"
                                            f"<th>Mensagem</th></tr>{rows}</table>" if diags else "<p>Nenhum.</p>"))
    grafos.GRAPHS.clear()
    if P.valid:
        R = analise.analyse(P)
        ex, iv, ni = R["interp"]["exact"], R["interp"]["interval"], R["interp"]["nocond"]
        parts.append(
            "<h2>Horas do plano</h2><table><tr><th>Análise</th><th>Horas</th><th>Veredicto</th></tr>"
            f"<tr><td>AG (minHours)</td><td>≥ {R['min_hours']}</td><td>"
            f"{analise.verdict((R['min_hours'], analise.INF), P.limit, True)}</td></tr>"
            + "".join(f"<tr><td>{lab}</td><td>{analise.fmt_iv(x.hours)}</td><td>{analise.verdict(x.hours, P.limit)}</td></tr>"
                      for lab, x in (("Intervalos sem condições", ni), ("Intervalos com condições", iv),
                                     ("Avaliação exata", ex)))
            + "</table>")
        try:
            plan = _md_table_html(T.export(P.source, "md"))
        except ValueError as err:
            plan = f"<p class='erro'>Não disponível: {e(str(err))}</p>"
        parts.append("<h2>Plano efetivo</h2>" + plan)
        cols = []
        try:
            new, log, rounds = T.optimize(P.source)
            cols.append(
                f"<div><h3>Otimizado ({len(log)} alterações)</h3><pre>{e(new)}</pre>"
                f"<p>Mesmo plano que o original: <b>{'sim' if T.meaning(new) == T.meaning(P.source) else 'NÃO'}</b></p>"
                f"<details><summary>Registo</summary><pre>{e(chr(10).join(log))}</pre></details></div>")
            (out / f"{P.name}_otimizado.study").write_text(new, encoding="utf-8")
        except ValueError as err:
            cols.append(f"<div><h3>Otimizado</h3><p class='erro'>Não otimizado: {e(str(err))}</p></div>")
        try:
            flat = T.flatten(P.source, aggregate=True)
            cols.append(f"<div><h3>Planificado (agregado por UC)</h3><pre>{e(flat)}</pre></div>")
            (out / f"{P.name}_planificado.study").write_text(flat, encoding="utf-8")
        except ValueError as err:
            cols.append(f"<div><h3>Planificado</h3><p class='erro'>Não planificado: {e(str(err))}</p></div>")
        parts.append("<h2>Transformações</h2><div class='cols'>" + "".join(cols) + "</div>")
        (out / "analise.md").write_text("\n".join(analise.report_md(P, R)), encoding="utf-8")
        grafos.program_graphs(P, R, P.name)
        grafos.write_graphs(out, grafos.GRAPHS)
    grafos.write_viewer(out / "index.html", grafos.GRAPHS, f"StudyLang: relatório de {P.name}", "".join(parts))
    print(f"relatório em {out / 'index.html'}")
    return 0


def _md_table_html(md):
    out, rows = [], [l for l in md.splitlines() if l.startswith("|")]
    for l in md.splitlines():
        if l.startswith("Total"):
            out.append(f"<p>{html.escape(l).replace('**', '')}</p>")
    cells = [[c.strip() for c in r.strip("|").split("|")] for r in rows if not set(r) <= set("|-")]
    if cells:
        out.append("<table>" + "".join("<tr>" + "".join(f"<{'th' if i == 0 else 'td'}>{html.escape(c)}</{'th' if i == 0 else 'td'}>"
                                                         for c in row) + "</tr>" for i, row in enumerate(cells)) + "</table>")
    return "".join(out)


def cmd_exemplos(a):
    from parte1 import verificador
    verificador.main()
    return 0


def cmd_metricas(a):
    import runpy
    runpy.run_module("parte1.metricas_gramatica", run_name="__main__")
    return 0


def cmd_grafos_todos(a):
    grafos.GRAPHS.clear()
    grafos.main()
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="studylang", description="Ferramentas para a linguagem StudyLang.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("verificar", help="sintaxe e gramática de atributos")
    s.add_argument("ficheiro")
    s = sub.add_parser("analisar", help="análise estática e diagnósticos")
    s.add_argument("ficheiro")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--md", action="store_true", help="relatório completo em Markdown")
    g.add_argument("--json", action="store_true", help="resultado em JSON")
    s = sub.add_parser("diagnosticar", help="todos os diagnósticos em JSON, para editores ('-' lê do stdin)")
    s.add_argument("ficheiro")
    s = sub.add_parser("grafos", help="AST, CFG, DFG e PDG")
    s.add_argument("ficheiro")
    s.add_argument("-o", help="pasta de saída")
    s = sub.add_parser("otimizar", help="transformação que preserva o plano")
    s.add_argument("ficheiro")
    s.add_argument("-o", help="ficheiro de saída")
    s = sub.add_parser("planificar", help="plano desenrolado, só com STUDY constantes")
    s.add_argument("ficheiro")
    s.add_argument("--agregar", action="store_true", help="uma sessão por UC")
    s.add_argument("-o", help="ficheiro de saída")
    s = sub.add_parser("exportar", help="plano efetivo em Markdown, CSV ou JSON")
    s.add_argument("ficheiro")
    s.add_argument("--formato", choices=["md", "csv", "json"], default="md")
    s.add_argument("-o", help="ficheiro de saída")
    s = sub.add_parser("relatorio", help="página HTML com análise, transformações e grafos")
    s.add_argument("ficheiro")
    s.add_argument("-o", help="pasta de saída")
    sub.add_parser("exemplos", help="verificador da Parte I sobre os exemplos")
    sub.add_parser("metricas", help="métricas da gramática (NB07)")
    sub.add_parser("grafos-todos", help="todos os grafos em resultados/grafos/")
    a = ap.parse_args(argv)
    try:
        return globals()[f"cmd_{a.cmd.replace('-', '_')}"](a)
    except SyntaxProblem as e:
        print(f"{a.ficheiro}: {e}")
        return 1
    except ValueError as e:
        print(f"{a.ficheiro}: {e}")
        return 1
    except FileNotFoundError:
        print(f"ficheiro não encontrado: {a.ficheiro}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
