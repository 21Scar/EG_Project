"""
Fragmento da gramática de atributos da StudyLang escrito em LarkAG (NB06).

Mostra que as regras da secção 3.4 passam diretamente para a ferramenta das aulas, e compara
duas formas de tratar erros: a lista `errors` (a do projeto) e as condições de contexto (CC).
Cobre só UC, RESOURCE e STUDY com horas literais (propriedades P4 e P11).

O LarkAG não é preciso para usar o projeto. Para correr este ficheiro:
    pip install "git+https://github.com/nmacedo/LarkAG.git@ag-soundness-fixes"
    python -m parte1.fragmento_larkag
"""
LEXICO = r'''
STRING : /"[^"]*"/
INT : /[0-9]+/
'''

# (a) Erros como atributo sintetizado: todos são reportados.
COM_ERRORS = r'''
SA(start) { errors : list }
SA(ucs)   { env : list }
IA(stmts) { env : list }
SA(stmts) { min_hours : int, errors : list }
IA(stmt)  { env : list }
SA(stmt)  { min_hours : int, errors : list }

start : ucs "RESOURCE" "TIME" INT "HOURS" "PLAN" "{" stmts "}"
ER {
  stmts.env = ucs.env;
  start.errors = stmts.errors + (["P11: horas garantidas excedem RESOURCE TIME"] if stmts.min_hours > int(INT) else []);
}

ucs : ucs "UC" STRING
ER { ucs[1].env = ucs[2].env + [str(STRING)]; }
|
ER { ucs.env = []; }

stmts : stmts stmt
ER {
  stmts[2].env = stmts[1].env;
  stmt.env = stmts[1].env;
  stmts[1].min_hours = stmts[2].min_hours + stmt.min_hours;
  stmts[1].errors = stmts[2].errors + stmt.errors;
}
|
ER {
  stmts.min_hours = 0;
  stmts.errors = [];
}

stmt : "STUDY" STRING "FOR" INT "HOURS"
ER {
  stmt.min_hours = int(INT);
  stmt.errors = [] if str(STRING) in stmt.env else ["P4: UC " + str(STRING) + " não declarada"];
}
''' + LEXICO

# (b) Erros como condições de contexto: a avaliação para na primeira que falha.
COM_CC = r'''
SA(ucs)   { env : list }
IA(stmts) { env : list }
SA(stmts) { min_hours : int }
IA(stmt)  { env : list }
SA(stmt)  { min_hours : int }

start : ucs "RESOURCE" "TIME" INT "HOURS" "PLAN" "{" stmts "}"
ER { stmts.env = ucs.env; }
CC { stmts.min_hours <= int(INT) -> "P11: horas garantidas excedem RESOURCE TIME"; }

ucs : ucs "UC" STRING
ER { ucs[1].env = ucs[2].env + [str(STRING)]; }
|
ER { ucs.env = []; }

stmts : stmts stmt
ER {
  stmts[2].env = stmts[1].env;
  stmt.env = stmts[1].env;
  stmts[1].min_hours = stmts[2].min_hours + stmt.min_hours;
}
|
ER { stmts.min_hours = 0; }

stmt : "STUDY" STRING "FOR" INT "HOURS"
ER { stmt.min_hours = int(INT); }
CC { str(STRING) in stmt.env -> "P4: UC não declarada"; }
''' + LEXICO

VALIDO = '''UC "Redes" RESOURCE TIME 8 HOURS
PLAN { STUDY "Redes" FOR 5 HOURS STUDY "Redes" FOR 3 HOURS }'''
DOIS_ERROS = '''UC "Redes" RESOURCE TIME 8 HOURS
PLAN { STUDY "Redes" FOR 9 HOURS STUDY "Fisica" FOR 1 HOURS }'''


def main():
    from lark_ag import ContextConditionError, Lark_AG

    com_errors, com_cc = Lark_AG(COM_ERRORS), Lark_AG(COM_CC)
    for nome, programa in (("válido", VALIDO), ("dois erros", DOIS_ERROS)):
        print(f"Programa {nome}:")
        print("  atributo errors:       ", com_errors.process(programa).errors)
        try:
            com_cc.process(programa)
            print("  condições de contexto:  sem erros")
        except ContextConditionError as e:
            print("  condições de contexto: ", " ".join(str(e).split()))


if __name__ == "__main__":
    main()
