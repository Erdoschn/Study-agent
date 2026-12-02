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

function quotePowerShell(value) {
  return "'" + String(value).replaceAll("'", "''") + "'";
}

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

  const paths = targets.map(quotePowerShell).join(", ");
  const script = String.raw`
$ErrorActionPreference = "Stop"
$paths = @(${paths})
$lowFound = $false
try {
    foreach ($candidate in $paths) {
        $sddl = [string](Get-Acl -LiteralPath $candidate -Audit).Sddl
        if ($sddl -match '\(ML;[^)]*;;;LW\)') {
            Write-Output ("LOW_INTEGRITY" + [char]9 + $candidate)
            $lowFound = $true
        }
    }
} catch {
    Write-Error ("ACL_PREFLIGHT_ERROR: " + $_.Exception.Message)
    exit 24
}
if ($lowFound) { exit 23 }
exit 0
`;

  const encoded = Buffer.from(script, "utf16le").toString("base64");
  const result = spawnSync(
    "powershell.exe",
    [
      "-NoLogo",
      "-NoProfile",
      "-NonInteractive",
      "-ExecutionPolicy",
      "Bypass",
      "-EncodedCommand",
      encoded
    ],
    {
      encoding: "utf8",
      windowsHide: true,
      timeout: 15000
    }
  );

  if (result.error) {
    console.error("[windows-acl-preflight] could not inspect Windows ACLs:", result.error.message);
    process.exitCode = 1;
    return;
  }
  if (result.status === 23) {
    if (result.stdout) process.stderr.write(result.stdout);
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
  if (result.status !== 0) {
    if (result.stdout) process.stderr.write(result.stdout);
    if (result.stderr) process.stderr.write(result.stderr);
    console.error("[windows-acl-preflight] unable to verify ACL integrity labels; refusing to launch Electron.");
    process.exitCode = 1;
    return;
  }

  console.log("[windows-acl-preflight] checked " + targets.length + " path(s); no Low Integrity label found.");
}

main();
