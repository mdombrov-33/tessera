#!/usr/bin/env node
const { spawn } = require("node:child_process");

const target = process.platform + "-" + process.arch;
const name = "@tessera/cli-" + target;
const executable = process.platform === "win32" ? "tessera.exe" : "tessera";
const version = require("./package.json").version;

let binary;
try {
  if (require(name + "/package.json").version !== version) throw new Error();
  binary = require.resolve(name + "/" + executable);
} catch {
  console.error("Tessera " + version + " needs " + name +
    ". Check platform support and reinstall with npm --include=optional.");
  process.exit(1);
}

const child = spawn(binary, process.argv.slice(2), { stdio: "inherit" });
const handlers = new Map();
for (const signal of ["SIGINT", "SIGTERM", "SIGHUP"]) {
  const forward = () => child.kill(signal);
  handlers.set(signal, forward);
  process.on(signal, forward);
}
child.on("error", (error) => {
  console.error("Cannot start Tessera:", error.message);
  process.exitCode = 1;
});
child.on("exit", (code, signal) => {
  for (const [key, handler] of handlers) process.off(key, handler);
  if (signal) process.kill(process.pid, signal);
  else process.exitCode = code;
});
