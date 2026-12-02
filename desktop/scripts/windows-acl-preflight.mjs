import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const scriptDirectory = path.dirname(fileURLToPath(import.meta.url));
const desktopRoot = path.resolve(scriptDirectory, "..");
const repositoryRoot = path.resolve(desktopRoot, "..");
const electronExecutable = path.join(
  desktopRoot,
  "node_modules",
  "electron",
  "dist",
  "electron.exe"
);

function defaultTargets() {
  return [
    repositoryRoot,
    desktopRoot,
    electronExecutable,
    process.execPath
  ].filter((candidate, index, values) =>
    existsSync(candidate) && values.indexOf(candidate) === index
  );
}

function main() {
  if (process.platform !== "win32") {
    console.log("[windows-acl-preflight] skipped: Windows-only check.");
    return;
  }

  const explicitTargets = process.argv.slice(2).filter(Boolean);
  const targets = explicitTargets.length
    ? explicitTargets.map((candidate) => path.resolve(candidate))
    : defaultTargets();

  if (!targets.length) {
    console.error("[windows-acl-preflight] no existing paths were available to inspect.");
    process.exitCode = 1;
    return;
  }

  const lowIntegrityPaths = [];
  for (const target of targets) {
    const result = spawnSync("icacls.exe", [target], {
      encoding: "utf8",
      windowsHide: true,
      timeout: 15000
    });

    if (result.error || result.status !== 0) {
      const detail = result.error?.message || result.stderr || ("exit code " + result.status);
      console.error("[windows-acl-preflight] unable to inspect " + target + ": " + String(detail).trim());
      process.exitCode = 1;
      return;
    }

    const output = String(result.stdout || "") + "\n" + String(result.stderr || "");
    if (/Low Mandatory Level\\s*:/i.test(output)) {
      lowIntegrityPaths.push(target);
    }
  }

  if (lowIntegrityPaths.length) {
    for (const target of lowIntegrityPaths) {
      console.error("[windows-acl-preflight] LOW_INTEGRITY: " + target);
    }
    console.error(
      [
        "",
        "Study Agent refused to start Electron because a runtime path has a Low Mandatory Integrity label.",
        "This can be left behind when an external workspace-write sandbox changes the checkout ACL.",
        "Study Agent does not rewrite foreign ACLs automatically.",
        "Move the development checkout outside that sandbox-managed workspace, or restore its ACL using the sandbox vendor's supported repair procedure.",
        "The packaged Squirrel installer uses a separate per-user LocalAppData installation directory."
      ].join("\n")
    );
    process.exitCode = 1;
    return;
  }

  console.log("[windows-acl-preflight] checked " + targets.length + " path(s); no Low Integrity label found.");
}

main();
