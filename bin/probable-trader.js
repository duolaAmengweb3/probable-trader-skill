#!/usr/bin/env node
"use strict";

const { spawn } = require("child_process");
const path = require("path");
const { ensureEnvironment, checkPython, installDeps } = require("../lib/setup");

const PROB_PY = path.resolve(__dirname, "..", "scripts", "prob.py");

// Handle "setup-python" — force (re)install deps
if (process.argv[2] === "setup-python") {
  try {
    const pythonBin = checkPython();
    console.log("Python found: " + pythonBin);
    // Remove marker to force reinstall
    const fs = require("fs");
    const marker = path.resolve(__dirname, "..", ".probable", ".deps-installed");
    if (fs.existsSync(marker)) {
      fs.unlinkSync(marker);
    }
    installDeps(pythonBin);
    console.log("Setup complete.");
  } catch (err) {
    console.error("Error:", err.message);
    process.exit(1);
  }
  process.exit(0);
}

// For --help / -h / no args, only need python check (skip pip install)
const userArgs = process.argv.slice(2);
const helpOnly =
  userArgs.length === 0 ||
  userArgs.includes("--help") ||
  userArgs.includes("-h");

let pythonBin;
try {
  if (helpOnly) {
    pythonBin = checkPython();
  } else {
    pythonBin = ensureEnvironment();
  }
} catch (err) {
  console.error("Error:", err.message);
  process.exit(1);
}

// Forward all args after "probable-trader" to prob.py
const args = [PROB_PY, ...process.argv.slice(2)];

const child = spawn(pythonBin, args, {
  stdio: "inherit",
  cwd: path.resolve(__dirname, ".."),
});

child.on("error", (err) => {
  console.error("Failed to start Python:", err.message);
  process.exit(1);
});

child.on("close", (code) => {
  process.exit(code ?? 1);
});
