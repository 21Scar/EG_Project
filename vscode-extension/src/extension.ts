import { spawn } from "node:child_process";
import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";

/** Registo devolvido por `studylang.py diagnosticar` (linhas e colunas começam em 1). */
interface DiagnosticRecord {
  message: string;
  line: number;
  column: number;
  end_line: number;
  end_column: number;
  phase: string;
  code: string;
  severity: "error" | "warning" | "information";
}

const DEBOUNCE_MS = 300;

const SEVERITY: Record<DiagnosticRecord["severity"], vscode.DiagnosticSeverity> = {
  error: vscode.DiagnosticSeverity.Error,
  warning: vscode.DiagnosticSeverity.Warning,
  information: vscode.DiagnosticSeverity.Information
};

export function activate(context: vscode.ExtensionContext): void {
  const collection = vscode.languages.createDiagnosticCollection("studylang");
  const output = vscode.window.createOutputChannel("StudyLang");
  const timers = new Map<string, NodeJS.Timeout>();

  /** Analisa o texto atual e publica os diagnósticos; devolve-os, ou undefined se já não servem. */
  async function analyse(
    document: vscode.TextDocument
  ): Promise<vscode.Diagnostic[] | undefined> {
    const version = document.version;
    const records = await runFrontEnd(document);
    // O documento pode ter mudado ou sido fechado enquanto o Python corria.
    if (document.isClosed || document.version !== version) {
      return undefined;
    }
    const diagnostics = records.map(toDiagnostic);
    collection.set(document.uri, diagnostics);
    return diagnostics;
  }

  function cancel(document: vscode.TextDocument): void {
    const key = document.uri.toString();
    clearTimeout(timers.get(key));
    timers.delete(key);
  }

  /** Espera por uma pausa na escrita, para não lançar um processo por tecla. */
  function schedule(document: vscode.TextDocument): void {
    if (document.languageId !== "studylang") {
      return;
    }
    cancel(document);
    timers.set(
      document.uri.toString(),
      setTimeout(() => {
        cancel(document);
        analyse(document).catch((error) => {
          collection.delete(document.uri);
          output.appendLine(`Análise automática falhou: ${text(error)}`);
        });
      }, DEBOUNCE_MS)
    );
  }

  context.subscriptions.push(
    collection,
    output,
    vscode.commands.registerCommand("studylang.verify", async () => {
      const document = vscode.window.activeTextEditor?.document;
      if (document?.languageId !== "studylang") {
        void vscode.window.showInformationMessage(
          "Abre primeiro um ficheiro .study."
        );
        return;
      }
      cancel(document);
      try {
        const diagnostics = await analyse(document);
        if (diagnostics) {
          void vscode.window.showInformationMessage(summary(diagnostics));
        }
      } catch (error) {
        void vscode.window.showErrorMessage(
          `Não foi possível analisar o ficheiro: ${text(error)}`
        );
      }
    }),
    vscode.workspace.onDidOpenTextDocument(schedule),
    vscode.workspace.onDidChangeTextDocument((event) => schedule(event.document)),
    vscode.workspace.onDidCloseTextDocument((document) => {
      cancel(document);
      collection.delete(document.uri);
    }),
    { dispose: () => timers.forEach((timer) => clearTimeout(timer)) }
  );

  vscode.workspace.textDocuments.forEach(schedule);
}

/** Envia o texto do editor (mesmo por guardar) para o Python e lê os diagnósticos em JSON. */
function runFrontEnd(document: vscode.TextDocument): Promise<DiagnosticRecord[]> {
  const root = findProjectRoot(document);
  if (!root) {
    return Promise.reject(
      new Error("não encontrei studylang.py; abre a pasta do projeto StudyLang.")
    );
  }
  const python = vscode.workspace
    .getConfiguration("studylang")
    .get<string>("pythonPath", "python");

  return new Promise((resolve, reject) => {
    const child = spawn(python, [path.join(root, "studylang.py"), "diagnosticar", "-"], {
      cwd: root,
      env: { ...process.env, PYTHONIOENCODING: "utf-8" }
    });
    let stdout = "";
    let stderr = "";
    child.stdout.setEncoding("utf8").on("data", (chunk: string) => (stdout += chunk));
    child.stderr.setEncoding("utf8").on("data", (chunk: string) => (stderr += chunk));
    child.stdin.on("error", () => undefined); // o motivo chega por "error" ou "close"
    child.on("error", reject);
    child.on("close", (code) => {
      if (code !== 0) {
        reject(new Error(stderr.trim() || `o Python terminou com o código ${code}`));
        return;
      }
      try {
        resolve(JSON.parse(stdout) as DiagnosticRecord[]);
      } catch (error) {
        reject(error);
      }
    });
    child.stdin.end(document.getText(), "utf8");
  });
}

/** Procura studylang.py nas pastas acima do ficheiro e depois nas pastas abertas. */
function findProjectRoot(document: vscode.TextDocument): string | undefined {
  const candidates: string[] = [];
  if (document.uri.scheme === "file") {
    let folder = path.dirname(document.uri.fsPath);
    while (!candidates.includes(folder)) {
      candidates.push(folder);
      folder = path.dirname(folder);
    }
  }
  for (const folder of vscode.workspace.workspaceFolders ?? []) {
    candidates.push(folder.uri.fsPath);
  }
  return candidates.find((folder) => fs.existsSync(path.join(folder, "studylang.py")));
}

/** As posições do VS Code começam em 0; as do Lark começam em 1. */
function toDiagnostic(record: DiagnosticRecord): vscode.Diagnostic {
  const diagnostic = new vscode.Diagnostic(
    new vscode.Range(
      record.line - 1,
      record.column - 1,
      record.end_line - 1,
      record.end_column - 1
    ),
    record.message,
    SEVERITY[record.severity]
  );
  diagnostic.source = `StudyLang ${record.phase}`;
  diagnostic.code = record.code;
  return diagnostic;
}

function summary(diagnostics: vscode.Diagnostic[]): string {
  const count = (severity: vscode.DiagnosticSeverity) =>
    diagnostics.filter((d) => d.severity === severity).length;
  const errors = count(vscode.DiagnosticSeverity.Error);
  const warnings = count(vscode.DiagnosticSeverity.Warning);
  return errors + warnings === 0
    ? "StudyLang: plano válido, sem erros nem avisos."
    : `StudyLang: ${errors} erro(s) e ${warnings} aviso(s). Consulta a vista Problemas.`;
}

function text(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
