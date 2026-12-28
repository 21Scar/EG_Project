# 3. Especificação Semântica

Esta secção identifica as propriedades da *StudyLang* que não podem ser determinadas apenas pela sintaxe e especifica-as através de uma gramática de atributos (AG). A AG é avaliada pelo verificador `parte1/verificador.py`, que percorre a árvore devolvida pelo `Lark` e calcula os atributos descritos abaixo; cada função do verificador corresponde a um grupo de produções (ver 3.6).

## 3.1. Propriedades Semânticas

| # | Propriedade | Onde é violada nos exemplos |
|---|---|---|
| P1 | Uma UC só pode ser declarada uma vez (identificada pelo nome) | Ex. 3, linha 4 |
| P2 | No máximo uma declaração `RESOURCE TIME` | Ex. 4, linha 4 |
| P3 | `CREDITS` depende do nível: obrigatório em cada UC de `UNIVERSITY`; proibido em `SECONDARY`, tanto na declaração da UC como em `u.CREDITS` | Ex. 4, linha 2; Ex. 3, linhas 3 e 20 |
| P4 | Uma UC referida em `STUDY "nome"` ou na lista de um `FOR EACH` tem de estar declarada; `STUDY id` exige que `id` seja o iterador de um `FOR EACH` | Ex. 3, linha 10 |
| P5 | Um nome usado numa expressão ou atribuído tem de estar declarado e visível (âmbito estático por bloco); a atribuição só é válida sobre uma variável | Ex. 3, linhas 11 e 17 |
| P6 | Não é permitido redeclarar um nome no mesmo bloco (o *shadowing* em blocos interiores é permitido) | Ex. 3, linha 14 |
| P7 | Só um iterador tem atributos: `id.CREDITS` / `id.DIFFICULTY` exigem que `id` seja iterador de UC | Ex. 3, linha 22 |
| P8 | Tipos: as expressões são inteiras; um iterador não pode ser usado como número; as comparações são entre inteiros; as horas são inteiras | (sem exemplo dedicado) |
| P9 | Divisão por zero constante é proibida | Ex. 3, linha 23 |
| P10 | As horas de um `STUDY` têm de ser positivas (quando constantes) | Ex. 4, linha 5 |
| P11 | As horas garantidas pelo plano não podem exceder `RESOURCE TIME` (se existir exatamente um `RESOURCE`) | Ex. 3, linha 8 (12 > 5) |

Resultado de `python studylang.py exemplos` sobre os exemplos da secção 1.4:

```text
=== Ex1 - universitário (válido) ===
OK: sintaxe e semântica válidas
=== Ex2 - secundário (válido) ===
OK: sintaxe e semântica válidas
=== Ex3 - secundário (10 erros semânticos) ===
  linha 3: UC "Matematica": CREDITS não existe no nível SECONDARY
  linha 4: UC "Matematica" repetida
  linha 8: horas garantidas (12) excedem RESOURCE TIME (5)
  linha 10: UC "Fisica" não declarada
  linha 11: 'total' não é uma variável declarada
  linha 14: redeclaração de 'x' no mesmo bloco
  linha 17: 'y' não declarado
  linha 20: CREDITS não existe no nível SECONDARY
  linha 22: 'x' não é iterador de UC (não tem DIFFICULTY)
  linha 23: divisão por zero
=== Ex4 - universitário (erros de nível) ===
  linha 2: UC "Redes": CREDITS obrigatório no nível UNIVERSITY
  linha 4: mais do que um RESOURCE
  linha 5: horas têm de ser positivas
=== Ex5 - erro sintático (falta LEVEL) ===
ERRO SINTÁTICO (linha 2, col 1): token inesperado
=== Ex6 - erro sintático (palavra reservada como nome) ===
ERRO SINTÁTICO (linha 2, col 12): token inesperado
```

**São erros semânticos estáticos.** As onze propriedades são verificadas sem executar o plano (NB06, "Static semantic errors"). Não cabem na gramática porque dependem do contexto: saber se uma UC foi declarada exige comparar duas partes distantes do programa, o que uma gramática independente de contexto não consegue exprimir em geral. Há erros que só dependem de valores, como `10 / (u.DIFFICULTY - 2)`. Numa linguagem comum seriam erros dinâmicos. Aqui também são detetados antes da execução, pela análise da secção 5.4.

## 3.2. Modelo de Ambiente

**Tipos dos nomes** guardados no ambiente: `uc` (UC declarada), `var` (variável inteira) e `iter` (iterador de `FOR EACH`, que referencia uma UC). Os nomes de UCs (as *strings*) e os nomes de variáveis/iteradores (os `ID`) vivem em **espaços de nomes separados**: escreve-se `uc:"Nome"` para os primeiros e `id:nome` para os segundos.

**Ambiente `env`:** o nível do estudante (`level ∈ {uni, sec}`) e uma pilha de âmbitos, cada um um conjunto de pares *(chave, tipo)*. Operações:

* `enter(env)` cria um novo âmbito vazio no topo da pilha (herdando os visíveis);
* `add(env, k, t)` acrescenta *(k, t)* ao âmbito do topo;
* `lookup(env, k)` procura *k* do topo para a base e devolve o tipo, ou `⊥` se não existir;
* `inCurrent(env, k)` é verdadeiro se *k* existe no âmbito do topo.

**Valores de expressões:** cada expressão tem os atributos `type ∈ {int, err}`, `const` (booleano: valor conhecido estaticamente) e `val` (inteiro, só significativo se `const`).

## 3.3. Atributos

| Símbolo | Herdados (↓) | Sintetizados (↑) |
|---|---|---|
| `start` | – | `errors` |
| `decl`, `resource_decl` | `env_in`, `nres_in`, `limit_in` | `env_out`, `errors`, `nres_out`, `limit_out` |
| `uc_decl`, `var_decl` | `env_in` | `env_out`, `errors` |
| `stmt` | `env_in` | `env_out`, `errors`, `minHours` |
| `plan`, `block`, `assign_stmt`, `study_stmt`, `if_stmt`, `else_part`, `foreach_stmt` | `env_in` | `errors`, `minHours` |
| `expr` | `env` | `type`, `const`, `val`, `errors` |
| `cond` | `env` | `errors` |
| `string_list` | `env` | `errors`, `count` |

`level` é herdado da raiz e propagado sem alteração (está dentro de `env`). `minHours` é um **limite inferior** das horas que o plano aloca com certeza: só conta alocações de valor constante, pelo que a verificação P11 nunca produz falsos positivos (se reporta excesso, o excesso existe).

## 3.4. Regras Semânticas

Notação: `A.x` é o atributo `x` do símbolo `A`; `++` concatena listas de erros; `[]` é a lista vazia. Dentro de uma produção, `env_in` sem símbolo é o do lado esquerdo e `level` é `env_in.level`. Os índices distinguem ocorrências: `expr` é a do lado esquerdo e `expr1`, `expr2` são as do lado direito.

Cada produção define **todos** os sintetizados do lado esquerdo e **todos** os herdados dos símbolos do lado direito. Esta completude é verificada automaticamente (secção 5.2.3).

### 3.4.1. Programa e declarações

```
start → STUDENT ID LEVEL level decl* plan
    env_0         = emptyEnv(level.kind)              // level.kind = uni | sec
    decl_1.env_in = env_0      decl_1.nres_in = 0      decl_1.limit_in = 0
    decl_i.env_in = decl_{i-1}.env_out                 // encadeamento da esquerda para a direita
    decl_i.nres_in = decl_{i-1}.nres_out      decl_i.limit_in = decl_{i-1}.limit_out
    plan.env_in   = decl_n.env_out
    nres = decl_n.nres_out      limit = decl_n.limit_out
    // caso base, sem declarações (n = 0): plan.env_in = env_0, nres = 0, limit = 0
    start.errors = ⋃ decl_i.errors ++ plan.errors
        ++ (if nres == 1 and plan.minHours > limit then [erro "horas garantidas excedem RESOURCE TIME"])  // P11

decl → uc_decl | var_decl                              // X é o símbolo do lado direito
    X.env_in       = decl.env_in
    decl.env_out   = X.env_out        decl.errors    = X.errors
    decl.nres_out  = decl.nres_in     decl.limit_out = decl.limit_in     // não alteram o RESOURCE

decl → resource_decl
    resource_decl.env_in = decl.env_in
    resource_decl.nres_in = decl.nres_in      resource_decl.limit_in = decl.limit_in
    decl.env_out  = resource_decl.env_out     decl.errors    = resource_decl.errors
    decl.nres_out = resource_decl.nres_out    decl.limit_out = resource_decl.limit_out

uc_decl → UC STRING { credits? difficulty }
    uc_decl.errors =
          (if lookup(env_in, uc:STRING) ≠ ⊥ then [erro "UC repetida"])                 // P1
       ++ (if level == uni and credits ausente  then [erro "CREDITS obrigatório"])     // P3
       ++ (if level == sec and credits presente then [erro "CREDITS não existe"])      // P3
    uc_decl.env_out = add(env_in, uc:STRING, uc)

resource_decl → RESOURCE TIME INT HOURS
    resource_decl.env_out  = env_in
    resource_decl.nres_out = nres_in + 1
    resource_decl.limit_out = (INT.val if nres_in == 0 else limit_in)    // conta o primeiro RESOURCE
    resource_decl.errors =
          (if nres_in ≥ 1 then [erro "mais do que um RESOURCE"])        // P2, na linha do RESOURCE a mais

var_decl → VAR ID = expr
    expr.env = var_decl.env_in
    var_decl.errors = expr.errors
        ++ (if inCurrent(env_in, id:ID) then [erro "redeclaração"])                   // P6
        ++ (if expr.type ≠ int and expr.errors == [] then [erro "tipo"])              // P8
    var_decl.env_out = add(env_in, id:ID, var)
```

### 3.4.2. Blocos e instruções

```
plan → PLAN block
    block.env_in = plan.env_in
    plan.errors  = block.errors       plan.minHours = block.minHours

block → { stmt* }
    stmt_1.env_in = enter(block.env_in)               // novo âmbito; o env_out do último stmt é descartado
    stmt_i.env_in = stmt_{i-1}.env_out
    block.errors   = ⋃ stmt_i.errors
    block.minHours = Σ stmt_i.minHours
    // caso base, bloco vazio: block.errors = [], block.minHours = 0

stmt → var_decl
    var_decl.env_in = stmt.env_in         stmt.errors = var_decl.errors
    stmt.env_out = var_decl.env_out       stmt.minHours = 0      // a declaração fica visível nas instruções seguintes
stmt → assign_stmt | study_stmt | if_stmt | foreach_stmt   // X é o símbolo do lado direito
    X.env_in = stmt.env_in
    stmt.errors = X.errors                stmt.minHours = X.minHours
    stmt.env_out = stmt.env_in            // estas instruções não declaram nomes no bloco

assign_stmt → ID = expr
    expr.env = env_in
    assign_stmt.errors = expr.errors
        ++ (if lookup(env_in, id:ID) ≠ var then [erro "não é uma variável declarada"])  // P5
        ++ (if expr.type ≠ int and expr.errors == [] then [erro "tipo"])                // P8
    assign_stmt.minHours = 0

study_stmt → STUDY STRING FOR expr HOURS
    expr.env = env_in
    study_stmt.errors = expr.errors
        ++ (if expr.type ≠ int and expr.errors == [] then [erro "horas têm de ser inteiras"])       // P8
        ++ (if expr.const and expr.val ≤ 0 then [erro "horas têm de ser positivas"])                // P10
        ++ (if lookup(env_in, uc:STRING) ≠ uc then [erro "UC não declarada"])                       // P4
    study_stmt.minHours = (expr.val if expr.const and expr.val > 0 else 0)

study_stmt → STUDY ID FOR expr HOURS
    (igual, mas a verificação P4 é: lookup(env_in, id:ID) ≠ iter → erro "não é iterador de UC")
```

### 3.4.3. Controlo de fluxo

```
if_stmt → IF ( cond ) block else_part?
    cond.env = env_in      block.env_in = env_in      else_part.env_in = env_in
    if_stmt.errors   = cond.errors ++ block.errors ++ else_part.errors
    if_stmt.minHours = min(block.minHours, else_part.minHours)
    // sem ELSE: if_stmt.errors = cond.errors ++ block.errors, if_stmt.minHours = 0

else_part → ELSE if_stmt | ELSE block                      // X é if_stmt ou block
    X.env_in = else_part.env_in
    else_part.errors = X.errors           else_part.minHours = X.minHours

foreach_stmt → FOR EACH ID IN [ string_list ] block
    string_list.env = env_in
    block.env_in    = add(enter(env_in), id:ID, iter)           // o iterador só existe no corpo do ciclo
    foreach_stmt.errors   = string_list.errors ++ block.errors
    foreach_stmt.minHours = string_list.count * block.minHours

string_list → STRING (, STRING)*
    string_list.count  = número de STRING
    string_list.errors = ⋃ (if lookup(env, uc:STRING_i) ≠ uc then [erro "UC não declarada"])    // P4
```

> Dentro de um ciclo, as expressões que usam `u.CREDITS` ou `u.DIFFICULTY` têm `const = false` (o valor depende da UC em cada iteração) e contribuem com 0 para `minHours`. O limite continua a ser um limite inferior válido. Uma extensão possível é avaliar o corpo uma vez por UC da lista, com o iterador ligado aos atributos concretos.

### 3.4.4. Expressões e condições

```
expr → INT
    type = int     const = true      val = INT.val      errors = []

expr → ID                                                              // factor "var"
    const = false      val = 0                             // val só tem significado se const
    type  = int if lookup(env, id:ID) == var else err
    errors = (if lookup == ⊥ then [erro "não declarado"]               // P5
              else if lookup ≠ var then [erro "não é numérico"])       // P8

expr → ID . attr_name                                                  // factor "attr"
    const = false      val = 0
    errors = (if lookup(env, id:ID) ≠ iter then [erro "não é iterador de UC"]                   // P7
              else if attr_name == CREDITS and level == sec then [erro "CREDITS não existe"])   // P3
    type = int if errors == [] else err

expr → - expr1
    expr1.env = expr.env
    type = expr1.type      const = expr1.const      val = -expr1.val      errors = expr1.errors

expr → expr1 (+ | - | *) expr2
    expr1.env = expr.env      expr2.env = expr.env
    type   = int if expr1.type == int and expr2.type == int else err
    const  = expr1.const and expr2.const
    val    = expr1.val (op) expr2.val if const else 0
    errors = expr1.errors ++ expr2.errors

expr → expr1 / expr2
    (igual às anteriores, com const = expr1.const and expr2.const and expr2.val ≠ 0
     e, em errors, + (if expr2.const and expr2.val == 0 then [erro "divisão por zero"]))       // P9

cond → expr1 REL_OP expr2                              // "compare"
    expr1.env = cond.env      expr2.env = cond.env
    cond.errors = expr1.errors ++ expr2.errors
        ++ (if expr1.type ≠ int or expr2.type ≠ int then [erro "comparação exige inteiros"])  // P8

cond → cond1 OR cond2 | cond1 AND cond2
    cond1.env = cond.env      cond2.env = cond.env
    cond.errors = cond1.errors ++ cond2.errors

cond → NOT cond1
    cond1.env = cond.env
    cond.errors = cond1.errors
```

## 3.5. Dependências e Ordem de Avaliação

* **Herdados:** `env_in` (e `env` nas expressões), `nres_in` e `limit_in` fluem de cima para baixo e da esquerda para a direita: o `env_out`/`nres_out`/`limit_out` de uma declaração é o `env_in`/`nres_in`/`limit_in` da seguinte, e o `env_in` do corpo de um `foreach_stmt` é construído a partir do do pai.
* **Sintetizados:** `type`, `const`, `val`, `errors`, `minHours`, `count`, `nres_out`, `limit_out` e `env_out` fluem das folhas para a raiz.
* **L-atribuída:** os atributos herdados de um símbolo dependem apenas do pai e dos irmãos à sua esquerda; os sintetizados, só dos filhos. O grafo de dependências é acíclico, e todos os atributos podem ser avaliados numa única passagem em profundidade, da esquerda para a direita, que é o que o verificador faz.

### Exemplo de avaliação (Ex. 3, linhas 8 e 10)

1. `start` cria `env_0` com `level = sec`. A primeira `uc_decl` ("Matematica", com `CREDITS`) gera o erro P3 (`CREDITS` no secundário), mas acrescenta `uc:"Matematica"` ao ambiente; a segunda gera P1 (UC repetida).
2. `plan.env_in = decl_n.env_out`; `block` cria um âmbito novo com `enter`.
3. `STUDY "Matematica" FOR 10 HOURS`: `lookup(env_in, uc:"Matematica") == uc` (sem erro); `expr.const = true`, `expr.val = 10` ⇒ `minHours = 10`.
4. `STUDY "Fisica" FOR 2 HOURS`: `lookup(env_in, uc:"Fisica") == ⊥` ⇒ erro P4; `minHours = 2`.
5. `block.minHours = 10 + 2 = 12`; em `start`, `nres == 1` e `12 > limit = 5` ⇒ erro P11 ("horas garantidas (12) excedem RESOURCE TIME (5)").

## 3.6. Correspondência com o Código

| Parte da AG | Função em `parte1/verificador.py` |
|---|---|
| `start`, declarações globais, P1/P2/P3/P11 | `check()` |
| `var_decl` | `var_decl()` |
| `block`, `stmt` | `block()`, `stmt()` |
| `if_stmt`, `else_part` | `if_stmt()` |
| `foreach_stmt`, `string_list` | `foreach()` |
| horas de um `STUDY` (P8, P10) | `check_hours()` |
| `expr` (tipos, `const`, `val`, P5, P7, P9) | `expr()` |
| `cond` | `cond()` |
| ambiente | classe `Env` |

O processamento semântico é feito **sobre a árvore**, depois do parser, e não por ações associadas às produções (tradução dirigida pela sintaxe). Com um parser LALR, os atributos herdados teriam de ser simulados com estado global. Com a árvore já construída, o ambiente desce naturalmente, e a mesma árvore serve também as análises e as transformações da Parte II.

As regras são avaliadas por funções recursivas que recebem os atributos herdados como argumento (o ambiente) e devolvem os sintetizados. É a estratégia de avaliação sobre a árvore que o NB06 descreve em "AGs with tree traversals". É possível porque a AG é L-atribuída: uma passagem em profundidade, da esquerda para a direita, tem sempre disponíveis os valores de que precisa.

Das classes do `Lark`, a mais próxima seria o `Interpreter`, que deixa controlar a ordem da travessia. O `Transformer` e o `Visitor` não servem diretamente, porque visitam os filhos sem lhes passar informação do pai, e o ambiente é herdado. As funções recursivas fazem o mesmo que um `Interpreter`, com os atributos herdados visíveis nos argumentos e os sintetizados no resultado.

## 3.7. Porque não usámos o LarkAG

O `LarkAG` das aulas gera o avaliador a partir das regras. Foi considerado, e o ficheiro `parte1/fragmento_larkag.py` escreve nele uma parte da nossa AG (declaração de UCs, `RESOURCE` e `STUDY`, com as propriedades P4 e P11). As regras passam quase diretamente. Por exemplo, a sequência de instruções:

```text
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
```

Os índices seguem a convenção do `LarkAG`: `stmts[1]` é o lado esquerdo e `stmts[2]` a ocorrência do lado direito. A lista `stmt*` passa a uma regra recursiva, para o ambiente poder ser passado em cada passo.

**Erros: atributo ou condição de contexto?** No `LarkAG`, a forma natural de exprimir as propriedades P1 a P11 são as condições de contexto (`CC`). Quando uma falha, é lançada uma exceção e a avaliação para. Num plano com dois erros, o fragmento mostra a diferença:

```text
$ python -m parte1.fragmento_larkag
Programa dois erros:
  atributo errors:        ['P4: UC "Fisica" não declarada', 'P11: horas garantidas excedem RESOURCE TIME']
  condições de contexto:  P4: UC não declarada
```

Queríamos mostrar ao estudante todos os erros de uma vez, por isso `errors` é um atributo sintetizado que sobe até à raiz.

**Razões da escolha.** Sendo `errors` um atributo, o fragmento prova que o `LarkAG` também serviria. Preferimos as funções recursivas porque:

* a gramática fica num só ficheiro, `gramatica.lark`, partilhado pelo verificador, pelas métricas e por toda a Parte II. No `LarkAG`, as regras semânticas são escritas dentro da gramática, e teríamos de manter duas versões;
* cada erro precisa da posição no texto, que os nós do `Lark` guardam. Na interface do `LarkAG` apresentada no NB06, os terminais são usados como texto (`str(ID)`, `int(INT)`);
* é um protótipo, instalado a partir de um repositório, e o projeto passaria a depender dele para funcionar.

**O que se perde.** Com o `LarkAG`, a especificação seria executada diretamente. Assim, a correspondência entre as regras da secção 3.4 e o código é da nossa responsabilidade. Compensamos com a tabela 3.6, com a verificação automática das regras (secção 5.2.3) e com os testes.
