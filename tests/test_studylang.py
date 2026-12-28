"""
Testes da toolchain StudyLang:  python -m unittest discover -s tests -v

  * exemplos: resultados esperados do verificador, das análises e das transformações;
  * propriedades sobre programas válidos gerados aleatoriamente (semente fixa):
      - pretty-printer: parse(pretty(t)) == t
      - otimização e planificação preservam o significado (sequência de sessões)
      - otimização é idempotente e nunca aumenta o número de instruções
      - intervalos sólidos e minHours limite inferior: minHours (AG) ≤ horas exatas ∈ intervalos
  * regressões: comparação com um avaliador independente, também com o código numa só linha
    e com RESOURCE TIME.
"""
import contextlib
import io
import importlib.util
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lark import Lark  # noqa: E402

from parte1 import verificador as cs  # noqa: E402
from parte2 import analise_estatica as analise  # noqa: E402
from parte2 import representacoes_intermedias as ir  # noqa: E402
from parte2 import transformacoes as T  # noqa: E402
import studylang  # noqa: E402

EX = ROOT / "exemplos"


def ex(name):
    return (EX / name).read_text(encoding="utf-8")


def n_stmts(source):
    return sum(1 for l in source.splitlines() if l.strip().split(" ")[0] in ("VAR", "STUDY", "IF", "FOR")
               or " = " in l and not l.strip().startswith(("UC", "VAR")))


# --------------------------------------------------------------------------
# Gerador de programas aleatórios
# --------------------------------------------------------------------------
class Gen:
    def __init__(self, rng):
        self.r = rng

    def program(self):
        r = self.r
        self.uni = r.random() < 0.5
        self.ucs = [f"UC{i}" for i in range(r.randint(1, 4))]
        lines = [f"STUDENT Teste LEVEL {'UNIVERSITY' if self.uni else 'SECONDARY'}"]
        for u in self.ucs:
            cr = f"CREDITS {r.randint(1, 9)} " if self.uni else ""
            lines.append(f'UC "{u}" {{ {cr}DIFFICULTY {r.randint(1, 5)} }}')
        self.scopes = [{}]
        for _ in range(r.randint(0, 2)):
            lines.append(self.var_decl())
        lines.append("PLAN " + self.block(0))
        return "\n".join(lines) + "\n"

    def visible(self, kind):
        seen = {}
        for s in self.scopes:
            seen.update(s)
        return [n for n, k in seen.items() if k == kind]

    def expr(self, d=0):
        r = self.r
        opts = ["int"] + (["var"] if self.visible("var") else []) + (["attr"] if self.visible("iter") else [])
        if d < 2:
            opts += ["bin", "bin"]
        k = r.choice(opts)
        if k == "int":
            return str(r.randint(0, 6))
        if k == "var":
            return r.choice(self.visible("var"))
        if k == "attr":
            a = r.choice(["DIFFICULTY", "CREDITS"] if self.uni else ["DIFFICULTY"])
            return f"{r.choice(self.visible('iter'))}.{a}"
        op = r.choice(["+", "+", "-", "*", "/"])
        rhs = str(r.randint(1, 3)) if op == "/" else self.expr(d + 1)   # divisor sempre positivo
        return f"({self.expr(d + 1)} {op} {rhs})"

    def cond(self, d=0):
        r = self.r
        k = r.random()
        if d < 1 and k < 0.2:
            return f"{self.cond(d + 1)} {r.choice(['AND', 'OR'])} {self.cond(d + 1)}"
        if d < 1 and k < 0.3:
            return f"NOT {self.expr()} {r.choice(['<', '<=', '>', '>=', '==', '!='])} {self.expr()}"
        return f"{self.expr()} {r.choice(['<', '<=', '>', '>=', '==', '!='])} {self.expr()}"

    def var_decl(self):
        free = [n for n in "abchxy" if n not in self.scopes[-1]]
        name = self.r.choice(free)
        e = self.expr()
        self.scopes[-1][name] = "var"
        return f"VAR {name} = {e}"

    def block(self, depth):
        self.scopes.append({})
        stmts = [self.stmt(depth) for _ in range(self.r.randint(0 if depth else 1, 4))]
        self.scopes.pop()
        ind = "    " * (depth + 1)
        return "{\n" + "".join(f"{ind}{s}\n" for s in stmts) + "    " * depth + "}"

    def stmt(self, depth):
        r = self.r
        opts = ["var", "study", "study"]
        if self.visible("var"):
            opts.append("assign")
        if depth < 3:
            opts += ["if", "for"]
        k = r.choice(opts)
        if k == "var":
            return self.var_decl()
        if k == "assign":
            return f"{r.choice(self.visible('var'))} = {self.expr()}"
        if k == "study":
            its = self.visible("iter")
            target = r.choice(its) if its and r.random() < 0.6 else f'"{r.choice(self.ucs)}"'
            return f"STUDY {target} FOR {self.expr()} + 1 HOURS"
        if k == "if":
            s = f"IF ( {self.cond()} ) {self.block(depth + 1)}"
            if r.random() < 0.6:
                s += f" ELSE {self.block(depth + 1)}"
            return s
        it = r.choice([n for n in "uvw" if n not in self.visible("iter")] or ["u"])
        lst = r.sample(self.ucs, r.randint(1, len(self.ucs)))
        self.scopes.append({it: "iter"})
        body = self.block(depth + 1)
        self.scopes.pop()
        return f"FOR EACH {it} IN [ {', '.join(chr(34) + u + chr(34) for u in lst)} ] {body}"


def random_programs(n, seed=2627):
    rng, out, tries = random.Random(seed), [], 0
    while len(out) < n and tries < 50 * n:
        tries += 1
        s = Gen(rng).program()
        P = ir.Program("aleatorio", s)
        if not P.valid:
            continue
        trace = analise.exact(P).trace
        if trace and all(h > 0 for _, h in trace) and len(trace) <= 200:
            out.append(s)
    return out


RANDOM = random_programs(150)


# --------------------------------------------------------------------------
# Exemplos
# --------------------------------------------------------------------------
class TestGramatica(unittest.TestCase):
    TEXT = (ROOT / "parte1" / "gramatica.lark").read_text(encoding="utf-8")

    @unittest.skipUnless(importlib.util.find_spec("interegular"), "requer interegular (requirements.txt)")
    def test_lalr_sem_conflitos(self):
        # sem strict=True, o Lark resolve conflitos shift/reduce em silêncio
        Lark(self.TEXT, parser="lalr", lexer="basic", strict=True)

    def test_exemplos_sem_ambiguidade(self):
        earley = Lark(self.TEXT, parser="earley", lexer="basic", ambiguity="explicit")
        for f in ("ex1_universitario", "ex2_secundario", "ex3_erros_secundario", "ex4_erros_universitario", "ex7_analise"):
            self.assertEqual(list(earley.parse(ex(f + ".study")).find_data("_ambig")), [], f)


class TestExemplos(unittest.TestCase):
    def test_verificador_parte1(self):
        self.assertEqual(cs.check(cs.parser.parse(ex("ex1_universitario.study"))), [])
        self.assertEqual(cs.check(cs.parser.parse(ex("ex2_secundario.study"))), [])
        self.assertEqual(len(cs.check(cs.parser.parse(ex("ex3_erros_secundario.study")))), 10)
        self.assertEqual(len(cs.check(cs.parser.parse(ex("ex4_erros_universitario.study")))), 3)

    def test_erro_sintatico_indica_esperado(self):
        with self.assertRaises(studylang.SyntaxProblem) as c:
            studylang.load(EX / "ex5_erro_sintatico.study")
        self.assertIn("esperado: LEVEL", str(c.exception))

    def test_horas(self):
        for f, exact, interval, mh in (("ex1_universitario.study", 29, (9, 39), 3),
                                       ("ex2_secundario.study", 21, (12, 27), 0),
                                       ("ex7_analise.study", 14, (6, 22), 0)):
            P = ir.Program(f, ex(f))
            R = analise.analyse(P)
            self.assertEqual(R["interp"]["exact"].hours, (exact, exact), f)
            self.assertEqual(R["interp"]["interval"].hours, interval, f)
            self.assertEqual(R["min_hours"], mh, f)

    def test_ex2_excede_recurso(self):
        P = ir.Program("ex2", ex("ex2_secundario.study"))
        codes = [d[2] for d in analise.diagnostics(P) if d[0] == "erro"]
        self.assertEqual(codes, ["HORAS"])

    def test_ex7_ramo_inalcancavel_e_codigo_morto(self):
        P = ir.Program("ex7", ex("ex7_analise.study"))
        codes = {d[2] for d in analise.diagnostics(P)}
        self.assertTrue({"COND_CONST", "INALCANCAVEL", "DEF_MORTA", "SEM_EFEITO"} <= codes)

    def test_ambitos_evitam_dependencia_falsa(self):
        P = ir.Program("ex2", ex("ex2_secundario.study"))
        self.assertEqual(len(ir.dependencies(P)["false"]), 1)

    def test_otimizacao_ex7(self):
        new, log, _ = T.optimize(ex("ex7_analise.study"))
        self.assertNotIn("IF (", new)
        self.assertNotIn("total", new)
        self.assertIn("STUDY u FOR h + 1 HOURS", new)
        self.assertEqual(T.meaning(new), T.meaning(ex("ex7_analise.study")))
        self.assertTrue(any(l.startswith("l.15:") for l in log))   # linhas do ficheiro original

    def test_planificar_torna_p11_exata(self):
        flat = T.flatten(ex("ex2_secundario.study"), aggregate=True)
        P = ir.Program("flat", flat)
        self.assertTrue(any("excedem RESOURCE TIME" in m for _, m in P.errors))

    def test_exportar(self):
        t = T.plan_table(ex("ex1_universitario.study"))
        self.assertEqual(t["total_horas"], 29)
        self.assertTrue(t["cumpre_recurso"])


# --------------------------------------------------------------------------
# Propriedades sobre programas aleatórios
# --------------------------------------------------------------------------
class TestPropriedades(unittest.TestCase):
    def test_ha_programas_suficientes(self):
        self.assertGreaterEqual(len(RANDOM), 150)

    def test_pretty_printer_inverso_do_parser(self):
        for s in RANDOM + [ex("ex1_universitario.study"), ex("ex2_secundario.study"), ex("ex7_analise.study")]:
            t = cs.parser.parse(s)
            p = T.pretty(t)
            self.assertEqual(cs.parser.parse(p), t, s)
            self.assertEqual(T.pretty(cs.parser.parse(p)), p)

    def test_otimizacao_preserva_significado(self):
        for s in RANDOM:
            new, _, _ = T.optimize(s)
            self.assertTrue(ir.Program("o", new).valid, new)
            self.assertEqual(T.meaning(new), T.meaning(s), s)
            self.assertLessEqual(n_stmts(new), n_stmts(T.pretty(cs.parser.parse(s))), s)

    def test_otimizacao_idempotente(self):
        for s in RANDOM[:60]:
            once, _, _ = T.optimize(s)
            twice, log, _ = T.optimize(once)
            self.assertEqual(once, twice, s)
            self.assertEqual(log, [])

    def test_planificacao_preserva_significado(self):
        for s in RANDOM:
            self.assertEqual(T.meaning(T.flatten(s)), T.meaning(s), s)
            agg = T.meaning(T.flatten(s, aggregate=True))
            self.assertEqual(T.hours_per_uc(agg), T.hours_per_uc(T.meaning(s)), s)

    def test_analises_solidas(self):
        for s in RANDOM:
            P = ir.Program("a", s)
            h = analise.exact(P).hours[0]
            for mode in ("interval", "nocond"):
                lo, hi = analise.Interp(P, mode).run().hours
                self.assertTrue(lo <= h <= hi, (mode, s))
            self.assertLessEqual(analise.ag_min_hours(P), h, s)

    def test_ag_l_atribuida_nos_aleatorios(self):
        from parte2 import visualizacao as grafos
        for s in RANDOM[:40]:
            g, root = grafos.ag_instance(cs.parser.parse(s))
            self.assertEqual(grafos.check_l_attributed(g), [])
            self.assertEqual(grafos.single_pass_order(g, root), [])

    def test_ag_completa(self):
        from parte2 import visualizacao as grafos
        for g in grafos.local_productions():
            self.assertEqual(grafos.check_complete(g), [])
        casos_base = ["STUDENT A LEVEL SECONDARY PLAN { }"]     # sem declarações nem instruções
        for s in casos_base + RANDOM[:40]:
            self.assertEqual(grafos.check_complete(grafos.ag_instance(cs.parser.parse(s))[0]), [], s)
        g = grafos.local_productions()[-1]                       # a verificação apanha uma regra em falta
        g.G.clear()
        self.assertTrue(grafos.check_complete(g))


# --------------------------------------------------------------------------
# Avaliador independente (não usa resolve() nem Interp, para os testes não serem circulares)
# --------------------------------------------------------------------------
def oracle(P):
    """Sessões (UC, horas) do plano, executando a árvore com uma pilha de âmbitos."""
    trace = []
    arith = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b,
             "mul": lambda a, b: a * b, "div": lambda a, b: a // b}
    rel = {"<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b,
           ">=": lambda a, b: a >= b, "==": lambda a, b: a == b, "!=": lambda a, b: a != b}

    def scope_of(scopes, name):
        return next(s for s in reversed(scopes) if name in s)

    def value(scopes, tok):
        return scope_of(scopes, str(tok))[str(tok)]

    def ev(e, sc):
        c = e.children
        if e.data == "num":
            return int(c[0])
        if e.data == "var":
            return value(sc, c[0])
        if e.data == "attr":
            return P.ucs[value(sc, c[0])][str(c[1].children[0])]
        if e.data == "neg":
            return -ev(c[0], sc)
        return arith[e.data](ev(c[0], sc), ev(c[1], sc))

    def cond(e, sc):
        c = e.children
        if e.data == "not_":
            return not cond(c[0], sc)
        if e.data == "and_":
            return cond(c[0], sc) and cond(c[1], sc)
        if e.data == "or_":
            return cond(c[0], sc) or cond(c[1], sc)
        return rel[str(c[1])](ev(c[0], sc), ev(c[2], sc))

    def block(b, sc):
        sc = sc + [{}]
        for s in b.children:
            stmt(s, sc)

    def stmt(s, sc):
        c = s.children
        if s.data == "var_decl":
            sc[-1][str(c[0])] = ev(c[1], sc)
        elif s.data == "assign_stmt":
            scope_of(sc, str(c[0]))[str(c[0])] = ev(c[1], sc)
        elif s.data == "study_stmt":
            uc = str(c[0])[1:-1] if c[0].type == "STRING" else value(sc, c[0])
            trace.append((uc, ev(c[1], sc)))
        elif s.data == "if_stmt":
            if cond(c[0], sc):
                block(c[1], sc)
            elif len(c) == 3:
                p = c[2].children[0]
                stmt(p, sc) if p.data == "if_stmt" else block(p, sc)
        else:
            for u in c[1].children:
                block(c[2], sc + [{str(c[0]): str(u)[1:-1]}])

    scopes = [{}]
    for d in P.tree.children[2:-1]:
        if d.data == "var_decl":
            stmt(d, scopes)
    block(P.tree.children[-1].children[0], scopes)
    return trace


HEAD = 'STUDENT A LEVEL SECONDARY\nUC "M" { DIFFICULTY 2 }\n'
ONE_LINE = [" ".join(s.split()) for s in RANDOM]      # tudo numa linha: âmbitos sem ajuda das linhas
_rng = random.Random(1)
WITH_LIMIT = [s.replace("PLAN", f"RESOURCE TIME {_rng.randint(1, 40)} HOURS\nPLAN", 1) for s in RANDOM]


class TestDiagnosticosEditor(unittest.TestCase):
    """Registos JSON usados pela extensão VS Code (NB09)."""

    @staticmethod
    def text_at(source, d):
        lines = source.split("\n")
        assert d["line"] == d["end_line"], d
        return lines[d["line"] - 1][d["column"] - 1:d["end_column"] - 1]

    def test_codigos_e_intervalos_do_ex3(self):
        s = ex("ex3_erros_secundario.study")
        ds = studylang.diagnose(s)
        self.assertEqual([d["code"] for d in ds], ["P3", "P1", "P11", "P4", "P5", "P6", "P5", "P3", "P7", "P9"])
        self.assertEqual({d["phase"] for d in ds}, {"semantic"})
        self.assertEqual(self.text_at(s, ds[6]), "y")
        self.assertEqual(self.text_at(s, ds[8]), "x.DIFFICULTY")
        self.assertEqual(self.text_at(s, ds[9]), "10 / 0")

    def test_inclui_analise_da_parte2(self):
        s = ex("ex2_secundario.study")
        ds = studylang.diagnose(s)
        self.assertEqual([(d["code"], d["severity"]) for d in ds],
                         [("HORAS", "error"), ("SEM_EFEITO", "warning"), ("DEF_MORTA", "warning")])
        self.assertEqual([self.text_at(s, d) for d in ds], ["PLAN {", "VAR extra = 1", "extra = extra + 1"])

    def test_erros_lexicos_e_sintaticos(self):
        for body, phase, code, text in (("PLAN { ; }", "lexical", "unexpected-character", ";"),
                                        ('PLAN {\n STUDY "M FOR 3 HOURS\n STUDY "M" FOR 2 HOURS\n}', "lexical",
                                         "unterminated-string", '"M FOR 3 HOURS'),
                                        ("PLAN { VAR a=1b=2 }", "lexical", "malformed-number", "1b"),
                                        ("PLAN { VAR STUDY = 1 }", "syntactic", "unexpected-token", "STUDY"),
                                        ("PLAN {\n VAR x = 1\n\n", "syntactic", "unexpected-end", "")):
            (d,) = studylang.diagnose(HEAD + body)
            self.assertEqual((d["phase"], d["code"], self.text_at(HEAD + body, d)), (phase, code, text))
        self.assertIn("fim do ficheiro", d["message"])
        self.assertEqual((d["line"], d["column"]), (4, 11))

    def test_so_sugere_tokens_possiveis(self):
        (d,) = studylang.diagnose(HEAD + 'PLAN { STUDY "M" FOR 1.5 HOURS }')
        self.assertEqual(d["message"], "encontrado '.'; esperado: *, +, -, /, HOURS")

    def test_uc_sem_estudo_aponta_para_a_declaracao(self):
        (d,) = studylang.diagnose(HEAD + "PLAN { }\n")
        self.assertEqual((d["code"], self.text_at(HEAD, d)), ("UC_SEM_ESTUDO", 'UC "M" { DIFFICULTY 2 }'))

    def test_intervalos_validos_nos_aleatorios(self):
        for s in RANDOM:
            for d in studylang.diagnose(s):
                self.assertTrue(self.text_at(s, d), (d, s))


class TestRegressoes(unittest.TestCase):
    """Erros encontrados na revisão do projeto."""

    def test_exportar_recusa_divisao_por_zero(self):
        s = HEAD + 'PLAN { FOR EACH u IN [ "M" ] { STUDY u FOR 4 / (u.DIFFICULTY - 2) HOURS } }\n'
        self.assertEqual([d["code"] for d in studylang.diagnose(s)], ["DIV_ZERO"])
        for fmt in ("md", "csv", "json"):
            with self.assertRaisesRegex(ValueError, "divisão por zero"):
                T.export(s, fmt)

    def test_sombreamento_na_mesma_linha(self):
        s = HEAD + 'PLAN { VAR x = 1 IF ( 1 > 0 ) { VAR x = 5 } STUDY "M" FOR x HOURS }\n'
        self.assertEqual(T.meaning(s), [("M", 1)])
        self.assertEqual(T.meaning(T.optimize(s)[0]), [("M", 1)])

    def test_if_vazio_nao_torna_o_resto_inalcancavel(self):
        for c in ("1 > 2", "1 > 0"):
            s = HEAD + f'PLAN {{\n IF ( {c} ) {{ }}\n STUDY "M" FOR 3 HOURS\n}}\n'
            self.assertEqual(analise.analyse(ir.Program("p", s))["unreachable"], set())

    def test_otimizar_recusa_plano_com_erro_escondido(self):
        for decl, h in (("RESOURCE TIME 5 HOURS\nVAR h = 10\n", "h"), ("VAR h = 0\n", "h"), ("VAR h = 0\n", "1 / h")):
            s = HEAD + decl + f'PLAN {{\n STUDY "M" FOR {h} HOURS\n}}\n'
            self.assertTrue(ir.Program("p", s).valid)
            with self.assertRaisesRegex(ValueError, r"revelou erros no plano: l\.\d+"):
                T.optimize(s)

    def test_relatorio_de_plano_com_erro_escondido(self):
        for decl, h in (("RESOURCE TIME 5 HOURS\nVAR h = 10\n", "h"), ("VAR h = 0\n", "1 / h")):
            with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
                f = Path(d) / "p.study"
                f.write_text(HEAD + decl + f'PLAN {{\n STUDY "M" FOR {h} HOURS\n}}\n', encoding="utf-8")
                self.assertEqual(studylang.main(["relatorio", str(f), "-o", str(Path(d) / "r")]), 0)
                self.assertIn("revelou erros no plano", (Path(d) / "r" / "index.html").read_text(encoding="utf-8"))

    def test_contra_avaliador_independente(self):
        for s in RANDOM + ONE_LINE + WITH_LIMIT:
            P = ir.Program("p", s)
            if not P.valid:                     # o limite sorteado pode já violar a P11
                continue
            R = analise.analyse(P)
            ex, expected = R["interp"]["exact"], oracle(P)
            self.assertEqual(ex.trace, expected, s)
            self.assertFalse([n for n in R["unreachable"] if ex.visits[n]], s)
            try:
                new = T.optimize(s)[0]
            except ValueError:                  # recusa: só pode acontecer se houver mesmo excesso
                self.assertGreater(sum(h for _, h in expected), P.limit, s)
                continue
            self.assertEqual(oracle(ir.Program("o", new)), expected, s)


if __name__ == "__main__":
    unittest.main()
