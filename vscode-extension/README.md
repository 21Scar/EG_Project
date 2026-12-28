# StudyLang para VS Code

Extensão local para ficheiros `.study`. Oferece realce de sintaxe e mostra os
erros e avisos **enquanto se escreve**: sintaxe, gramática de atributos e análise
estática (por exemplo, horas a mais ou código sem efeito). Os problemas aparecem
sublinhados no texto e na vista **Problemas**.

## Requisitos

- VS Code 1.85 ou superior;
- Node.js e npm;
- Python e as dependências do projeto instaladas (`pip install -r requirements.txt`).

## Executar em modo de desenvolvimento

1. Abre a pasta `vscode-extension` no VS Code.
2. No terminal integrado, instala as dependências (só da primeira vez):

   ```bash
   npm install
   ```

3. Carrega em `F5`. A extensão é compilada e abre-se uma janela
   **Extension Development Host** com a raiz do repositório.
4. Nessa janela, abre `exemplos/ex2_secundario.study`. Na vista **Problemas**
   (`Ctrl+Shift+M`) aparecem um erro (21 horas com 20 disponíveis) e dois avisos.
5. Muda `RESOURCE TIME 20 HOURS` para `25`: o erro desaparece sem guardares o
   ficheiro e fica uma nota informativa.

O comando **StudyLang: Verificar ficheiro** (`Ctrl+Shift+P`) analisa logo o
ficheiro e mostra um resumo.

## Se não aparecerem problemas

- O comando Python predefinido é `python`. Se as dependências estiverem noutro
  ambiente, altera `studylang.pythonPath` nas definições do VS Code.
- A extensão procura `studylang.py` nas pastas acima do ficheiro e depois nas
  pastas abertas.
- As falhas da análise automática ficam registadas em **Output > StudyLang**.

## Como funciona

A extensão envia o texto do editor para `studylang.py diagnosticar -` e recebe os
diagnósticos em JSON. Só os converte para o VS Code: toda a análise fica no Python.
