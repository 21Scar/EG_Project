import { execFile } from "node:child_process";
import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";

interface VerificationResult {
  code: number;
  stdout: string;
  stderr: string;
}

export function activate(context: vscode.ExtensionContext): void {
  const diagnostics = vscode.languages.createDiagnosticCollection("studylang");
  const output = vscode.window.createOutputChannel("StudyLang");

  context.subscriptions.push(
    diagnostics,
    output,
    vscode.commands.registerCommand("studylang.verify", async () => {
      const editor = vscode.window.activeTextEditor;
      if (!editor || editor.document.languageId !== "studylang") {
        void vscode.window.showInformationMessage(
          "Abre primeiro um ficheiro .study."
        );
        return;
      }

      const document = editor.document;
      if (document.isDirty) {
        const choice = await vscode.window.showWarningMessage(
          "O ficheiro tem alterações por guardar.",
          "Guardar e verificar"
        );
        if (choice !== "Guardar e verificar") {
          return;
        }
        if (!(await document.save())) {
          return;
        }
      }

      if (document.uri.scheme !== "file") {
        void vscode.window.showErrorMessage(
          "A validação StudyLang só suporta ficheiros locais."
        );
        return;
      }

      const workspace = vscode.workspace.getWorkspaceFolder(document.uri);
      if (!workspace) {
        void vscode.window.showErrorMessage(
          "Abre a pasta do projeto StudyLang no VS Code antes de validar."
        );
        return;
      }

      const scriptPath = path.join(workspace.uri.fsPath, "studylang.py");
      if (!fs.existsSync(scriptPath)) {
        void vscode.window.showErrorMessage(
          "Não encontrei studylang.py na pasta aberta. Abre a raiz do projeto."
        );
        return;
      }

      const pythonPath = vscode.workspace
        .getConfiguration("studylang")
        .get<string>("pythonPath", "python");

      try {
        const result = await runVerifier(
          pythonPath,
          scriptPath,
          document.uri.fsPath,
          workspace.uri.fsPath
        );
        const problems = parseDiagnostics(result.stdout, document);
        diagnostics.set(document.uri, problems);

        output.clear();
        output.appendLine(result.stdout.trimEnd());
        if (result.stderr.trim()) {
          output.appendLine(result.stderr.trimEnd());
        }

        if (result.code !== 0 && problems.length === 0) {
          output.show(true);
          void vscode.window.showErrorMessage(
            `O verificador terminou com código ${result.code} sem diagnósticos reconhecidos. Consulta o canal StudyLang.`
          );
        } else if (problems.length > 0) {
          output.show(true);
          void vscode.window.showWarningMessage(
            `StudyLang encontrou ${problems.length} problema(s).`
          );
        } else {
          void vscode.window.showInformationMessage(
            "StudyLang: sintaxe e semântica válidas."
          );
        }
      } catch (error) {
        const message =
          error instanceof Error ? error.message : String(error);
        void vscode.window.showErrorMessage(
          `Não foi possível executar o verificador StudyLang: ${message}`
        );
      }
    }),
    vscode.workspace.onDidCloseTextDocument((document) => {
      diagnostics.delete(document.uri);
    })
  );
}

function runVerifier(
  pythonPath: string,
  scriptPath: string,
  filePath: string,
  cwd: string
): Promise<VerificationResult> {
  return new Promise((resolve, reject) => {
    execFile(
      pythonPath,
      [scriptPath, "verificar", filePath],
      { cwd, encoding: "utf8" },
      (error, stdout, stderr) => {
        if (!error) {
          resolve({ code: 0, stdout, stderr });
        } else if (typeof error.code === "number") {
          resolve({ code: error.code, stdout, stderr });
        } else {
          reject(error);
        }
      }
    );
  });
}

function parseDiagnostics(
  output: string,
  document: vscode.TextDocument
): vscode.Diagnostic[] {
  const diagnostics: vscode.Diagnostic[] = [];
  const lines = document.getText().split(/\r?\n/);
  const syntaxError = output.match(
    /erro sintático na linha (\d+), coluna (\d+): ([^\r\n]+)/
  );

  if (syntaxError) {
    const line = clamp(Number(syntaxError[1]) - 1, 0, lines.length - 1);
    const startCharacter = clamp(
      Number(syntaxError[2]) - 1,
      0,
      lines[line].length
    );
    const endCharacter = Math.min(startCharacter + 1, lines[line].length);
    diagnostics.push(
      new vscode.Diagnostic(
        new vscode.Range(line, startCharacter, line, endCharacter),
        syntaxError[3],
        vscode.DiagnosticSeverity.Error
      )
    );
    return diagnostics;
  }

  const semanticError = /^\s*✖\s*l\.(\d+):\s*(.+)$/gm;
  for (const match of output.matchAll(semanticError)) {
    const line = clamp(Number(match[1]) - 1, 0, lines.length - 1);
    diagnostics.push(
      new vscode.Diagnostic(
        new vscode.Range(line, 0, line, lines[line].length),
        match[2],
        vscode.DiagnosticSeverity.Error
      )
    );
  }

  return diagnostics;
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}
