"use strict";

const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const PKG_ROOT = path.resolve(__dirname, "..");
const MARKER_DIR = path.join(PKG_ROOT, ".probable");
const MARKER_FILE = path.join(MARKER_DIR, ".deps-installed");

/**
 * Find a working python3 binary and verify version >= 3.10.
 * Returns the binary name (e.g. "python3") or throws.
 */
function checkPython() {
  const candidates = ["python3", "python"];
  for (const bin of candidates) {
    try {
      const raw = execFileSync(bin, ["--version"], {
        encoding: "utf-8",
        stdio: ["pipe", "pipe", "pipe"],
      }).trim();
      const match = raw.match(/Python\s+(\d+)\.(\d+)/);
      if (match) {
        const major = parseInt(match[1], 10);
        const minor = parseInt(match[2], 10);
        if (major === 3 && minor >= 10) {
          return bin;
        }
      }
    } catch {
      // binary not found, try next
    }
  }
  throw new Error(
    "Python 3.10+ is required but not found.\n" +
      "Install it from https://www.python.org/downloads/ and ensure it is on your PATH."
  );
}

/**
 * Try to run a pip install command. Returns true on success.
 */
function tryPipInstall(args) {
  try {
    execFileSync(args[0], args.slice(1), {
      stdio: "inherit",
    });
    return true;
  } catch {
    return false;
  }
}

/**
 * Check if `uv` is available.
 */
function hasUv() {
  try {
    execFileSync("uv", ["--version"], { stdio: ["pipe", "pipe", "pipe"] });
    return true;
  } catch {
    return false;
  }
}

/**
 * Install Python dependencies from requirements.txt (only once).
 * Tries multiple strategies: uv pip, pip, pip --user, pip --break-system-packages.
 */
function installDeps(pythonBin) {
  if (fs.existsSync(MARKER_FILE)) {
    return;
  }

  const reqFile = path.join(PKG_ROOT, "requirements.txt");
  if (!fs.existsSync(reqFile)) {
    throw new Error("requirements.txt not found at " + reqFile);
  }

  console.error("[probable-trader] Installing Python dependencies (first run)...");

  const strategies = [
    // 1. uv pip install (fast, respects PEP 668)
    ...(hasUv() ? [["uv", "pip", "install", "-r", reqFile]] : []),
    // 2. Standard pip
    [pythonBin, "-m", "pip", "install", "-r", reqFile],
    // 3. pip --user (avoids system site-packages)
    [pythonBin, "-m", "pip", "install", "--user", "-r", reqFile],
    // 4. pip --break-system-packages (PEP 668 override, last resort)
    [pythonBin, "-m", "pip", "install", "--break-system-packages", "-r", reqFile],
  ];

  for (const args of strategies) {
    console.error("[probable-trader] Trying: " + args.join(" "));
    if (tryPipInstall(args)) {
      // Write marker
      if (!fs.existsSync(MARKER_DIR)) {
        fs.mkdirSync(MARKER_DIR, { recursive: true });
      }
      fs.writeFileSync(MARKER_FILE, new Date().toISOString() + "\n");
      console.error("[probable-trader] Python dependencies installed successfully.");
      return;
    }
  }

  throw new Error(
    "Failed to install Python dependencies.\n" +
      "Try running manually:\n" +
      "  " + pythonBin + " -m pip install -r " + reqFile + "\n" +
      "Or use a virtual environment:\n" +
      "  " + pythonBin + " -m venv .venv && source .venv/bin/activate && pip install -r " + reqFile
  );
}

/**
 * Ensure Python environment is ready. Returns the python binary name.
 */
function ensureEnvironment() {
  const pythonBin = checkPython();
  installDeps(pythonBin);
  return pythonBin;
}

module.exports = { checkPython, installDeps, ensureEnvironment };
