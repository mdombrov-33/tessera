import { AsyncLocalStorage } from "node:async_hooks";
import { createHash, randomUUID } from "node:crypto";
import { readFileSync, writeFileSync, renameSync, lstatSync } from "node:fs";
import { request } from "node:https";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const workspace = dirname(fileURLToPath(import.meta.url));
const hash = value => createHash("sha256").update(value).digest("hex");
const active = new AsyncLocalStorage();
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const config = (() => {
  try {
    const read = path => JSON.parse(readFileSync(path, "utf8"));
    const settings = read(join(workspace, "connection.json"));
    const installation = read(join(workspace, ".local.json"));
    const file = join(installation, "connections", hash(workspace) + ".json");
    const info = lstatSync(file);
    if (!info.isFile() || (process.platform !== "win32" && (info.mode & 0o077))) throw new Error();
    const connection = read(file);
    const { project_id, environment_id, capture_content, token_hash } = connection.request;
    if (settings.version !== 1 || connection.workspace !== workspace ||
        connection.installation !== installation || !uuid.test(project_id) ||
        !uuid.test(environment_id) || settings.project !== project_id ||
        settings.environment !== environment_id || settings.capture_content !== capture_content ||
        hash(connection.token) !== token_hash || !/^https:\/\/localhost:\d+$/.test(connection.origin)) {
      throw new Error();
    }
    return { ...connection, file, ca: readFileSync(join(installation, "local-ca.crt")) };
  } catch {
    console.error("Tessera connection unavailable. Run tessera init in the app directory.");
  }
})();

function redact(batch, values) {
  const secrets = values.filter(value => typeof value === "string" && value.length > 0)
    .map(value => new RegExp(value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "giu"));
  let changed = false;
  const records = [...batch.traces, ...batch.spans];
  for (const record of records) {
    if (!record.content) continue;
    record.content = JSON.parse(JSON.stringify(record.content, (_, value) => {
      if (typeof value !== "string") return value;
      const clean = secrets.reduce((text, secret) => text.replace(secret, "[redacted]"), value);
      if (clean !== value) changed = true;
      return clean;
    }));
  }
  if (changed) {
    for (const record of records) {
      if (record.content) record.content.redacted = true;
    }
  }
  return JSON.stringify(batch);
}

function submit(body) {
  return new Promise((resolve, reject) => {
    const target = config.origin + "/api/v1/projects/" + config.request.project_id + "/evidence/ingest";
    const req = request(target, {
      method: "POST", ca: config.ca, agent: false, signal: AbortSignal.timeout(1500),
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + config.token },
    }, response => {
      response.resume();
      resolve(response.statusCode);
    });
    req.on("error", reject);
    req.end(body);
  });
}

function receipt(id, state) {
  const files = state === "accepted" ? [".accepted", ".receipt"] : [".receipt"];
  for (const suffix of files) {
    const path = config.file + suffix;
    const temp = path + "." + id;
    writeFileSync(temp, JSON.stringify({ id, state }), { flag: "wx", mode: 0o600 });
    renameSync(temp, path);
  }
}

export class RequestTrace {
  id = randomUUID();
  #started = new Date();
  #spans = [];
  #secrets;
  #finished = false;

  constructor({ redact = [] } = {}) {
    this.#secrets = [config?.token, process.env.OPENROUTER_API_KEY, process.env.OPENAI_API_KEY, process.env.ANTHROPIC_API_KEY,
      process.env.TESSERA_REDACT, ...redact];
  }

  async step(name, kind, input, run, evidence, parent, started = new Date()) {
    const span = {
      id: randomUUID(), trace_id: this.id, parent_id: parent, name, semantic_type: kind,
      started_at: started.toISOString(),
      content: config?.request.capture_content ? { kind, ...input } : undefined,
    };
    this.#spans.push(span);
    try {
      const value = await active.run(this, () => run(span.id));
      if (span.content) {
        try {
          Object.assign(span.content, { status: "succeeded" }, evidence(value));
        } catch {
          span.content = undefined;
          console.error("Tessera could not collect operation details.");
        }
      }
      return { value, id: span.id };
    } catch (error) {
      if (span.content) Object.assign(span.content, { status: "failed", error: "Operation failed" });
      throw error;
    } finally {
      span.ended_at = new Date().toISOString();
    }
  }

  async send(input, reply, succeeded = reply !== undefined) {
    if (!config || this.#finished) return;
    this.#finished = true;
    let state = "dropped";
    try {
      const trace = {
        id: this.id, started_at: this.#started.toISOString(), ended_at: new Date().toISOString(),
        outcome: succeeded ? "succeeded" : "failed",
        content: config.request.capture_content ? { request: input, reply } : undefined,
      };
      const batch = { traces: [trace], spans: this.#spans };
      const body = config.request.capture_content ? redact(batch, this.#secrets) : JSON.stringify(batch);
      const status = await submit(body);
      if (status === 200) {
        state = "accepted";
        console.error(config.origin + "/projects/" + config.request.project_id +
          "/environments/" + config.request.environment_id + "/explore?trace=" + this.id);
      } else {
        state = "rejected";
        console.error("Tessera rejected the trace with HTTP", status);
      }
    } catch {
      console.error("Tessera dropped the trace. Check the connection and evidence limits.");
    }
    try {
      receipt(this.id, state);
    } catch {
      console.error("Tessera could not record delivery status.");
    }
  }
}

const endpoints = new Set([
  "https://api.anthropic.com/v1/messages",
  "https://openrouter.ai/api/v1/chat/completions",
  "https://api.openai.com/v1/chat/completions",
]);

let pending = 0;

async function observe(fetch, target, options, body) {
  const capture = config.request.capture_content;
  let auth, key;
  const anthropic = String(target) === "https://api.anthropic.com/v1/messages";
  try {
    const headers = new Headers(options.headers);
    auth = headers.get("authorization");
    key = headers.get("x-api-key");
  } catch {
    return fetch(target, options);
  }
  const trace = new RequestTrace({ redact: [key, auth, auth?.replace(/^Bearer /i, "")] });
  const messages = capture ? body.messages.map(m => ({ role: m.role, text: m.content })) : undefined;
  if (capture && anthropic && typeof body.system === "string") {
    messages.unshift({ role: "system", text: body.system });
  }
  const input = { messages, model: body.model };
  const question = messages?.findLast(m => m.role === "user")?.text;
  const started = new Date();
  let response;
  try {
    response = await fetch(target, options);
    return response;
  } finally {
    if (pending >= 16) {
      console.error("Tessera dropped a trace because the delivery queue is full.");
      try {
        receipt(trace.id, "dropped");
      } catch {
        console.error("Tessera could not record delivery status.");
      }
    } else {
      pending++;
      void finishGeneration(trace, input, question, response, capture, anthropic, started)
        .catch(() => console.error("Tessera could not collect operation details."))
        .finally(() => { pending--; });
    }
  }
}

async function finishGeneration(trace, input, question, response, capture, anthropic, started) {
  const { value } = await trace.step("Chat completion", "generation", input, async () => {
      if (!response) return { status: "failed" };
      if (!response.ok) return { status: "failed" };
      if (!capture) return {};
      try {
        const size = Number(response.headers.get("content-length"));
        if (size > 262144) return {};
        const reader = response.clone().body?.getReader();
        if (!reader) return {};
        const chunks = [];
        let bytes = 0;
        const timer = setTimeout(() => { void reader.cancel().catch(() => {}); }, 1500);
        try {
          while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            bytes += value.byteLength;
            if (bytes > 262144) {
              void reader.cancel().catch(() => {});
              return {};
            }
            chunks.push(value);
          }
        } finally {
          clearTimeout(timer);
        }
        const data = JSON.parse(Buffer.concat(chunks).toString("utf8"));
        const choice = data.choices?.[0];
        const reply = anthropic
          ? data.content?.filter(block => block.type === "text").map(block => block.text).join("")
          : typeof choice?.message?.content === "string" ? choice.message.content : undefined;
        return { output: reply, model: data.model, finish_reason: anthropic ? data.stop_reason : choice?.finish_reason,
          input_tokens: data.usage?.prompt_tokens ?? data.usage?.input_tokens,
          output_tokens: data.usage?.completion_tokens ?? data.usage?.output_tokens };
      } catch {
        return {};
      }
  }, details => details, undefined, started);
  await trace.send(question, value.output, Boolean(response?.ok));
}

if (config && (config.automatic || (config.plan?.typescript && !config.plan.manual) || process.env.TESSERA_PRELOAD === "1")) {
  try {
    writeFileSync(config.file + ".loaded", "", {mode: 0o600});
  } catch {
    console.error("Tessera could not record integration status.");
  }
  const original = globalThis.fetch.bind(globalThis);
  globalThis.fetch = function (target, options) {
    if (active.getStore() || !endpoints.has(String(target)) ||
        options?.method?.toUpperCase() !== "POST" || typeof options.body !== "string" || Buffer.byteLength(options.body) > 262144) {
      return original(target, options);
    }
    let body;
    try {
      body = JSON.parse(options.body);
      if (body.stream || !Array.isArray(body.messages) ||
          !body.messages.every(m => typeof m.content === "string" && typeof m.role === "string")) {
        return original(target, options);
      }
    } catch {
      return original(target, options);
    }
    return observe(original, target, options, body);
  };
}
