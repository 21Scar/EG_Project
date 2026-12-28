# 4. Qualidade da Linguagem e da Gramática

## 4.1. Qualidade da Linguagem

A linguagem foi avaliada segundo os fatores internos de qualidade do NB7.

**Expressividade.** As construções correspondem a conceitos do domínio (`UC`, `STUDY … FOR … HOURS`, `RESOURCE TIME`, `LEVEL`), o que permite ao estudante escrever o plano de forma próxima da forma como pensa nele. Por outro lado, só existem números inteiros e não há noção de dias.

**Documentação.** Só existem comentários de linha (`//`), sem comentários de bloco nem anotações estruturadas. É um ponto fraco.

**Unicidade.** Há uma só forma de repetir (`FOR EACH`) e uma só forma de decidir (`IF / ELSE IF / ELSE`), o que facilita a aprendizagem e a leitura. A exceção é o `STUDY`, que aceita a UC pelo nome ou pelo iterador.

**Consistência.** As palavras-chave estão todas em maiúsculas e os blocos usam sempre chavetas. A principal inconsistência é que as UCs são referidas por strings e as variáveis por identificadores.

**Extensibilidade.** O utilizador não pode criar tipos ou construções novas: qualquer extensão obriga a alterar a gramática.

**Escalabilidade.** Em planos com muitas UCs, é preciso repetir os nomes das UCs em cada `FOR EACH`, porque não há forma de iterar sobre todas as UCs declaradas.

**Fiabilidade.** O verificador deteta 11 tipos de erro semântico (P1 a P11), como UCs não declaradas, variáveis usadas fora do seu âmbito ou horas que excedem o `RESOURCE TIME`. Os erros que escapam à AG, como as horas calculadas com variáveis, são detetados pela análise estática da Parte II (ver 4.4).

**Modularidade.** Não existem funções, módulos nem imports. Para o domínio, isto é aceitável, porque um plano de estudo é normalmente pequeno (um semestre com poucas UCs).

**Efeito nos utilizadores.** O NB07 relaciona cada fator com quatro aspetos do uso da linguagem. Na StudyLang (`+` ajuda, `−` prejudica, `=` sem efeito relevante):

| Fator | Aprender | Escrever | Compreender | Processar | Porquê |
|---|---|---|---|---|---|
| Expressividade (alta no domínio) | + | + | + | = | as palavras são as do estudante |
| Documentação (fraca) | = | = | − | = | só há comentários de linha |
| Unicidade (alta) | + | − | + | + | menos formas a conhecer e a processar, mas menos liberdade |
| Consistência (alta) | + | + | + | = | os blocos e as palavras-chave seguem sempre as mesmas regras |
| Extensibilidade (nula) | + | − | = | + | menos a aprender e a processar, mas nada se pode acrescentar |
| Escalabilidade (baixa) | = | − | − | = | os nomes das UCs repetem-se nos planos grandes |
| Fiabilidade (alta) | = | − | + | − | é preciso declarar tudo, e há mais verificações a fazer |
| Modularidade (nula) | = | − | − | = | não se reaproveitam partes de um plano |

O balanço adequa-se aos utilizadores: a linguagem favorece a aprendizagem e a compreensão, com algum custo na escrita de planos grandes. Dos fatores externos, trabalhámos o das ferramentas, com a linha de comandos e a extensão VS Code (secção 7).

## 4.2. Qualidade da Gramática

As métricas foram calculadas com o script `parte1/metricas_gramatica.py`, baseado no código do NB7.

| Métrica | Valor |
|---|---|
| Terminais | 40 |
| Não-terminais | 28 (25 escritos + 3 auxiliares gerados pelo Lark) |
| Produções | 57 |
| Produções unitárias | 15 |
| Não-terminais recursivos diretos | 9 |
| Ciclos de recursividade indireta | 2, com 3 e 6 não-terminais (secção 5.1) |
| Subgramáticas importadas | nenhuma; só o terminal `WS` de `common` |
| Comprimento médio / máximo das produções | 2,47 / 8 |
| Produções por não-terminal (média / máximo) | 2,04 / 5 |
| Grau médio de entrada / saída | 1,6 / 1,6 |
| Parser LALR (estados / entradas da tabela) | 117 / 650 |

**Produções unitárias.** Das 15, 8 servem para agrupar os tipos de declaração e de instrução, 5 para definir a cadeia de precedência dos operadores (`cond → or_cond → and_cond → not_cond` e `expr → term → factor`) e 2 são auxiliares geradas pelo Lark. Como representam conceitos com significado, ajudam a compreensão da gramática. Além disso, o `?` do Lark evita que apareçam como nós na árvore sintática, que fica mais simples de processar.

**Recursividade.** Dos 9 não-terminais recursivos, 4 são operadores binários com recursividade à esquerda, o que lhes dá associatividade à esquerda. Os operadores prefixos (`NOT`, `-`) usam recursividade à direita. Os restantes 3 são as regras auxiliares que o Lark gera para as listas (`*`).

**Tamanho e dependências.** As produções são curtas e cada não-terminal depende em média de menos de 2 outros, o que facilita a manutenção da gramática: alterar uma regra afeta poucas outras.

**Notação.** A gramática usa EBNF (`*` e `?`) para listas e partes opcionais e recursividade ao estilo BNF para os operadores. A mistura não é inconsistente, porque segue um critério: EBNF onde só interessa a sequência dos elementos, e recursividade onde interessa a estrutura das operações na árvore (cada operação gera um nó próprio, como `add` ou `mul`, com a associatividade correta).

**Métricas lexicográficas.** Os nomes dos não-terminais derivam dos conceitos que representam (por exemplo `study_stmt` e `foreach_stmt`). Das 21 palavras-chave, 12 são do domínio do estudo e 9 de programação, o que torna os programas próximos da linguagem natural (por exemplo `STUDY "X" FOR 8 HOURS`). Há 6 terminais flexíveis e 34 fixos. A linguagem só suporta comentários de linha, o que limita a documentação dos planos.

**Das métricas às características.** As métricas só interessam pelo seu efeito em usar a gramática (compreensão, derivação, manutenção) e em processá-la (reconhecimento, geração do parser):

| Propriedade medida | Compreensão | Derivação | Manutenção | Reconhecimento e geração |
|---|---|---|---|---|
| 57 produções e 28 não-terminais | lê-se numa página | – | fácil de percorrer | tabela pequena (117 estados, 650 entradas) |
| 15 produções unitárias | + dão nome a conceitos | − mais passos: um número numa condição passa por `expr → term → factor` | + um operador novo entra no nível certo | − mais estados e reduções |
| Produções curtas (média 2,47) | + | − derivações mais longas | + | = |
| Recursividade à esquerda nos operadores | dá a associatividade habitual | − menos natural do que à direita | + | = num parser LALR(1), que a aceita diretamente |
| Recursividade indireta (2 ciclos) | − exige seguir várias regras | permite aninhar sem limite | − alterar `block` afeta `IF`, `FOR EACH` e `PLAN` | = |
| EBNF nas listas | + mais compacta | + | + | o Lark gera 3 regras auxiliares |
| Poucas dependências (grau médio 1,6) | + | = | + | = |
| Nomes derivados do domínio | + | + | + | = |
| Um só ficheiro, sem subgramáticas | + está tudo à vista | = | − não se reaproveitam partes | = |

Há um compromisso assumido. As produções unitárias e a recursividade à esquerda tornam as derivações mais longas, mas em troca a precedência e a associatividade ficam na própria gramática, que assim não é ambígua. Para uma linguagem deste tamanho, o custo de processamento é desprezável: o reconhecimento LALR(1) é linear no tamanho do programa.

**Efeito na linguagem.** Uma gramática pequena e com nomes claros reflete-se na linguagem: poucas construções, uma só forma de repetir e de decidir, e mensagens de erro que podem dizer exatamente o que era esperado.

## 4.3. Qualidade da Gramática de Atributos

| Métrica | Valor |
|---|---|
| Atributos (herdados / sintetizados) | 13 (4 / 9) |
| Regras de avaliação | 124, das quais 11 constantes (secção 5.2) |
| Condições de contexto | 20 |
| Dependências entre atributos | 142 entre 97 ocorrências; grau médio 1,46 (secção 5.2.2) |
| Atributos atómicos / estruturados | 9 / 4 |

**Complexidade dos atributos.** A maioria dos atributos é atómica (números ou booleanos). Os estruturados são o ambiente (`env`), que é uma pilha de âmbitos, e a lista de mensagens de erro (`errors`). O ambiente é o atributo mais complexo, mas concentra num só sítio toda a informação sobre os nomes declarados (UCs, variáveis e iteradores) e os âmbitos onde são visíveis.

**Esquema de avaliação.** A gramática é L-atribuída: os atributos herdados dependem só do pai e dos irmãos à esquerda, por isso todos os atributos podem ser calculados numa só passagem pela árvore, da esquerda para a direita.

**Esquema de restrições.** As 20 condições de contexto não interrompem a análise: cada erro é acrescentado à lista `errors`. Isto permite ao utilizador ver todos os erros de uma só vez.

**Clareza dos nomes.** A maioria dos nomes vem dos conceitos que representam (`errors`, `minHours`, `limit`). Alguns são abreviaturas, como `env` (ambiente) e `nres_in` / `nres_out` (número de declarações `RESOURCE` já vistas antes e depois de cada declaração).

**Das métricas às características.**

| Propriedade | Compreensão | Manutenção | Avaliação dos atributos |
|---|---|---|---|
| 13 atributos com nomes claros | + poucos conceitos a fixar | + | = |
| 124 regras, a maioria cópias ou concatenações | = muitas, mas simples | − um atributo novo obriga a tocar em várias produções | + cada regra é barata |
| `env` estruturado | − é o atributo mais difícil de perceber | + os âmbitos mudam-se num só sítio | − é copiado sempre que se declara um nome |
| 20 condições de contexto, na produção a que dizem respeito | + | + | + todas avaliadas na mesma passagem |
| Grau médio de dependência 1,46 | + | + cada regra depende de poucos atributos | + |
| L-atribuída | + lê-se da esquerda para a direita | − uma regra nova tem de respeitar essa ordem | + uma só passagem |

As condições de contexto não mudam que árvores se podem derivar, mas restringem as que são válidas. Quanto à geração, o avaliador foi escrito à mão, por isso não há custo de geração, mas a correspondência com as regras tem de ser mantida por nós (secção 3.7).

## 4.4. Limitações e Melhorias

A avaliação da Parte I identificou sete limitações. A Parte II resolveu quatro delas, sem alterar a gramática nem a gramática de atributos. As outras três são da própria linguagem e continuam em aberto.

| Limitação | Estado | Como se resolveu, ou melhoria proposta |
|---|---|---|
| Variáveis não contam para as horas | resolvida | avaliação exata das horas (secção 5.4) |
| Horas que dependem de `u.CREDITS` ou `u.DIFFICULTY` não contam para o limite | resolvida | o corpo do `FOR EACH` é avaliado uma vez por UC (secção 5.4) |
| Mensagens de erro sintático pouco informativas | resolvida | a mensagem indica a posição e os tokens esperados (secção 7.3) |
| Divisão por zero só detetada com divisor constante | resolvida | diagnóstico `DIV_ZERO` (secção 5.6) |
| Condições sem agrupamento | em aberto | permitir parênteses nas condições |
| Só números inteiros e sem noção de dias | em aberto | números decimais e um limite diário de horas |
| É preciso repetir os nomes das UCs em cada `FOR EACH` | em aberto | permitir iterar sobre todas as UCs declaradas |

### 4.4.1. Limitações resolvidas na Parte II

**Horas que dependem de variáveis ou de atributos.** Com `VAR h = 10`, `STUDY "Matematica" FOR h HOURS` e `RESOURCE TIME 5 HOURS`, a AG não deteta o excesso. Para ela, uma variável tem sempre `const = false`, por isso o `STUDY` conta 0 horas para o `minHours`. É uma escolha conservadora: só conta as horas garantidas, para nunca acusar um erro que não existe. A Parte II mantém essa verificação e acrescenta-lhe a avaliação exata do plano, que assinala as 10 horas com o diagnóstico `HORAS`.

**Divisão por zero.** A AG deteta `10 / 0` e `5 / (2 - 2)`, mas não `10 / (u.DIFFICULTY - 2)`, que só falha para algumas UCs. A avaliação exata deteta este caso e indica a UC.

**Mensagens de erro sintático.** Antes diziam só "token inesperado". Agora indicam o que foi encontrado, o que era esperado e a coluna, na linha de comandos e no editor.

### 4.4.2. Limitações em aberto

**Condições sem agrupamento.** A linguagem não permite parênteses à volta de condições, por exemplo `(A OR B) AND C`. O programa dá erro sintático, porque o parser, ao ver `(`, espera uma expressão aritmética e não uma comparação. É possível escrever o mesmo usando a precedência `AND` > `OR`: `A AND C OR B AND C`. No entanto, a condição fica mais longa e menos legível, e `C` tem de ser repetido.

**Inteiros e sem dias.** Não se pode escrever `1.5 HOURS`, e o plano só tem um limite total de horas. Um limite diário exigiria a noção de dia na linguagem e uma nova condição de contexto.

**Repetição dos nomes das UCs.** Cada `FOR EACH` lista as UCs uma a uma. Num plano com muitas UCs isto é repetitivo, e é fácil esquecer uma. A Parte II atenua o problema com o aviso `UC_SEM_ESTUDO`, que assinala as UCs declaradas sem horas no plano.

## 4.5. Síntese

Em resumo, a StudyLang é adequada ao domínio do planeamento de estudo: as suas construções (`UC`, `STUDY … FOR … HOURS`, `RESOURCE TIME`, `LEVEL`) correspondem diretamente aos conceitos do estudante, e a linguagem tem uma só forma de repetir e de decidir, o que a torna fácil de aprender.

A gramática é pequena (57 produções), sem ambiguidade (o parser LALR(1) é construído sem conflitos, confirmado com o modo `strict` do Lark) e com poucas dependências entre símbolos, o que facilita a sua manutenção. A gramática de atributos é L-atribuída e avalia-se numa só passagem, reportando todos os erros de uma vez.

Os principais pontos fracos são a falta de documentação, a necessidade de repetir os nomes das UCs em planos grandes e as condições sem parênteses. As verificações que deixavam escapar erros, como as horas atribuídas através de variáveis, foram completadas pela análise estática da Parte II (secção 4.4).