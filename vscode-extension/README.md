# StudyLang para VS Code

Extensão local para ficheiros `.study`. A primeira versão oferece realce de
sintaxe e o comando **StudyLang: Verificar ficheiro**, que executa o verificador
Python do projeto e mostra os erros na vista **Problemas**.

## Requisitos

- VS Code 1.85 ou superior;
- Node.js e npm;
- Python e as dependências do projeto instaladas (`pip install -r requirements.txt`).

## Executar em modo de desenvolvimento

1. Abre a pasta `vscode-extension` no VS Code.
2. No terminal integrado, instala e compila a extensão:

   ```bash
   cd vscode-extension
   npm install
   npm run compile
   ```

3. Carrega em `F5`. Abre-se uma janela **Extension Development Host** com a
   raiz do repositório aberta.
4. Nessa janela, abre um ficheiro `.study` e executa
   **StudyLang: Verificar ficheiro** pela Command Palette (`Ctrl+Shift+P`).
5. Se o ficheiro tiver alterações por guardar, escolhe **Guardar e verificar**.
   Os erros aparecem na vista **Problemas**; o resultado completo aparece no
   canal **StudyLang**.

O comando Python predefinido é `python`. Se necessário, altera
`studylang.pythonPath` nas definições do VS Code para o executável Python do
ambiente onde instalaste as dependências.

Esta versão espera que a pasta aberta no VS Code seja a raiz do repositório,
onde está `studylang.py`. A validação corre quando invocada pelo utilizador;
esta extensão ainda não valida automaticamente enquanto se escreve.
