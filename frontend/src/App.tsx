import React, { useEffect, useMemo, useState } from "react";

type FunctionNode = {
  id: string;
  type: "function";
  name: string;
  function_name: string;
  user_description: string;
  input_schema: Record<string, string>;
  output_schema: Record<string, string>;
  constraints?: any;
  normalized_spec?: any | null;
  generated_code?: string | null;
  status: string;
};

type TesterNode = {
  id: string;
  type: "tester";
  name: string;
  target_node_id: string;
  generated_test_cases: any[];
  last_run_result?: any | null;
  status: string;
};

const API = "http://127.0.0.1:8000";

async function apiFetch(path: string, init?: RequestInit) {
  const r = await fetch(`${API}${path}`, init);
  const contentType = r.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const body = isJson ? await r.json().catch(() => null) : await r.text().catch(() => "");
  if (!r.ok) {
    const msg =
      (body && typeof body === "object" && (body.detail || body.message)) ||
      (typeof body === "string" && body) ||
      `Request failed (${r.status})`;
    throw new Error(msg);
  }
  return body;
}

function safeParseJson(text: string): { ok: true; value: any } | { ok: false; error: string } {
  try {
    const v = JSON.parse(text);
    return { ok: true, value: v };
  } catch (e: any) {
    return { ok: false, error: e?.message || "Invalid JSON" };
  }
}

export default function App() {
  const [functionNodes, setFunctionNodes] = useState<FunctionNode[]>([]);
  const [testerNodes, setTesterNodes] = useState<TesterNode[]>([]);
  const [selectedFnId, setSelectedFnId] = useState<string | null>(null);
  const [selectedTesterId, setSelectedTesterId] = useState<string | null>(null);

  // Create Function Node form
  const [fnName, setFnName] = useState("");
  const [fnFunctionName, setFnFunctionName] = useState("");
  const [fnDesc, setFnDesc] = useState("");
  const [fnInputSchemaText, setFnInputSchemaText] = useState(`{\n  "x": "int"\n}`);
  const [fnOutputSchemaText, setFnOutputSchemaText] = useState(`{\n  "result": "int"\n}`);

  // UI feedback
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);

  const selectedFn = useMemo(
    () => functionNodes.find((n) => n.id === selectedFnId) || null,
    [functionNodes, selectedFnId]
  );

  const selectedTester = useMemo(
    () => testerNodes.find((t) => t.id === selectedTesterId) || null,
    [testerNodes, selectedTesterId]
  );

  const testerForSelectedFn = useMemo(() => {
    if (!selectedFnId) return null;
    return testerNodes.find((t) => t.target_node_id === selectedFnId) || null;
  }, [testerNodes, selectedFnId]);

  async function refresh() {
    const data = await apiFetch("/nodes");
    setFunctionNodes(data.function_nodes || []);
    setTesterNodes(data.tester_nodes || []);
  }

  useEffect(() => {
    let mounted = true;
    refresh().catch((e) => {
      if (mounted) setErrorMsg(e.message);
    });
    return () => { mounted = false; };
  }, []);

  async function withBusy<T>(fn: () => Promise<T>) {
    setErrorMsg(null);
    setInfoMsg(null);
    setBusy(true);
    try {
      const res = await fn();
      return res;
    } catch (e: any) {
      setErrorMsg(e?.message || "Something went wrong");
      throw e;
    } finally {
      setBusy(false);
      // Auto-clear success messages after 3 seconds
      if (infoMsg) {
        setTimeout(() => setInfoMsg(null), 3000);
      }
    }
  }

  async function createFunctionNode() {
    await withBusy(async () => {
      const inParsed = safeParseJson(fnInputSchemaText);
      const outParsed = safeParseJson(fnOutputSchemaText);
      if (!inParsed.ok) throw new Error(`Input schema JSON error: ${inParsed.error}`);
      if (!outParsed.ok) throw new Error(`Output schema JSON error: ${outParsed.error}`);

      if (!fnName.trim()) throw new Error("Node name is required");
      if (!fnFunctionName.trim()) throw new Error("Function name is required");
      if (!fnDesc.trim()) throw new Error("Description is required");

      await apiFetch("/nodes/function", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: fnName.trim(),
          function_name: fnFunctionName.trim(),
          user_description: fnDesc.trim(),
          input_schema: inParsed.value,
          output_schema: outParsed.value,
          constraints: { pure_function: true, type_hints: true, docstring: true, external_libs: false },
        }),
      });

      setInfoMsg("Function node created.");
      setFnName("");
      setFnFunctionName("");
      setFnDesc("");
      await refresh();
    });
  }

  async function deleteNode(nodeId: string) {
    await withBusy(async () => {
      await apiFetch(`/nodes/${nodeId}`, { method: "DELETE" });
      setInfoMsg(`Deleted ${nodeId}`);
      if (selectedFnId === nodeId) setSelectedFnId(null);
      if (selectedTesterId === nodeId) setSelectedTesterId(null);
      await refresh();
    });
  }

  async function createTesterNode(targetFnId: string) {
    await withBusy(async () => {
      const t = await apiFetch("/nodes/tester", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target_node_id: targetFnId, name: "Tester" }),
      });
      setSelectedTesterId(t.id);
      setInfoMsg("Tester node created.");
      await refresh();
    });
  }

  async function normalizeSpec(fnId: string) {
    await withBusy(async () => {
      await apiFetch(`/nodes/function/${fnId}/normalize-spec`, { method: "POST" });
      setInfoMsg("Normalized spec generated.");
      await refresh();
    });
  }

  async function generateCode(fnId: string) {
    await withBusy(async () => {
      await apiFetch(`/nodes/function/${fnId}/generate-code`, { method: "POST" });
      setInfoMsg("Code generated.");
      await refresh();
    });
  }

  async function generateTests(testerId: string) {
    await withBusy(async () => {
      await apiFetch(`/nodes/tester/${testerId}/generate-tests`, { method: "POST" });
      setInfoMsg("Test cases generated.");
      await refresh();
    });
  }

  async function runTests(testerId: string) {
    await withBusy(async () => {
      await apiFetch(`/nodes/tester/${testerId}/run`, { method: "POST" });
      setInfoMsg("Tests executed.");
      await refresh();
    });
  }

  function SpecView({ node }: { node: FunctionNode }) {
    const draftSpec = {
      function_name: node.function_name,
      user_description: node.user_description,
      input_schema: node.input_schema,
      output_schema: node.output_schema,
      constraints: node.constraints || {},
      note: "This is the raw node specification (no LLM). Use 'Normalize Spec' to generate a refined spec.",
    };

    return (
      <div style={{ display: "grid", gap: 12 }}>
        <div>
          <div style={{ fontWeight: 700, marginBottom: 6 }}>Raw Node Specification</div>
          <pre style={{ whiteSpace: "pre-wrap", background: "#111827", color: "#e5e7eb", padding: 12, borderRadius: 8 }}>
            {JSON.stringify(draftSpec, null, 2)}
          </pre>
        </div>

        <div>
          <div style={{ fontWeight: 700, marginBottom: 6 }}>Normalized Spec (LLM)</div>
          <pre style={{ whiteSpace: "pre-wrap", background: "#111827", color: "#e5e7eb", padding: 12, borderRadius: 8 }}>
            {JSON.stringify(node.normalized_spec || {}, null, 2)}
          </pre>
        </div>
      </div>
    );
  }

  return (
    <div style={{ padding: 16, fontFamily: "ui-sans-serif, system-ui, -apple-system" }}>
      <h1 style={{ margin: 0 }}>Offline Python Assistant V1 (Nodes + Tester)</h1>
      <div style={{ marginTop: 8, color: "#4b5563" }}>
        Create a Function Node → Normalize Spec (optional) → Generate Code → Create Tester → Generate Tests → Run Tests
      </div>

      {(errorMsg || infoMsg) && (
        <div
          style={{
            marginTop: 12,
            padding: 12,
            borderRadius: 8,
            background: errorMsg ? "#fee2e2" : "#dcfce7",
            color: errorMsg ? "#991b1b" : "#14532d",
            border: `1px solid ${errorMsg ? "#fecaca" : "#bbf7d0"}`,
          }}
        >
          <b>{errorMsg ? "Error: " : "Info: "}</b>
          {errorMsg || infoMsg}
        </div>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "380px 1fr 1fr", gap: 16, marginTop: 16 }}>
        {/* Left: Create + Lists */}
        <div style={{ border: "1px solid #e5e7eb", borderRadius: 12, padding: 12 }}>
          <h2 style={{ marginTop: 0 }}>Create Function Node</h2>

          <label style={{ display: "block", fontWeight: 600, marginTop: 8 }}>Node name</label>
          <input
            value={fnName}
            onChange={(e) => setFnName(e.target.value)}
            placeholder="e.g., Normalize Phone"
            style={{ width: "100%", padding: 8, borderRadius: 8, border: "1px solid #d1d5db" }}
          />

          <label style={{ display: "block", fontWeight: 600, marginTop: 8 }}>Function name</label>
          <input
            value={fnFunctionName}
            onChange={(e) => setFnFunctionName(e.target.value)}
            placeholder="e.g., normalize_phone"
            style={{ width: "100%", padding: 8, borderRadius: 8, border: "1px solid #d1d5db" }}
          />

          <label style={{ display: "block", fontWeight: 600, marginTop: 8 }}>Description</label>
          <textarea
            value={fnDesc}
            onChange={(e) => setFnDesc(e.target.value)}
            placeholder="Describe behavior precisely. This is used for spec + code generation."
            rows={4}
            style={{ width: "100%", padding: 8, borderRadius: 8, border: "1px solid #d1d5db" }}
          />

          <label style={{ display: "block", fontWeight: 600, marginTop: 8 }}>Input schema (JSON)</label>
          <textarea
            value={fnInputSchemaText}
            onChange={(e) => setFnInputSchemaText(e.target.value)}
            rows={5}
            style={{ width: "100%", padding: 8, borderRadius: 8, border: "1px solid #d1d5db", fontFamily: "monospace" }}
          />

          <label style={{ display: "block", fontWeight: 600, marginTop: 8 }}>Output schema (JSON)</label>
          <textarea
            value={fnOutputSchemaText}
            onChange={(e) => setFnOutputSchemaText(e.target.value)}
            rows={5}
            style={{ width: "100%", padding: 8, borderRadius: 8, border: "1px solid #d1d5db", fontFamily: "monospace" }}
          />

          <button
            disabled={busy}
            onClick={createFunctionNode}
            style={{
              marginTop: 10,
              width: "100%",
              padding: 10,
              borderRadius: 10,
              border: "1px solid #111827",
              background: busy ? "#9ca3af" : "#111827",
              color: "white",
              cursor: busy ? "not-allowed" : "pointer",
            }}
          >
            {busy ? "Working..." : "Create Function Node"}
          </button>

          <hr style={{ margin: "16px 0" }} />

          <h2 style={{ marginTop: 0 }}>Function Nodes</h2>
          {functionNodes.length === 0 ? (
            <div style={{ color: "#6b7280" }}>No function nodes yet.</div>
          ) : (
            functionNodes.map((n) => (
              <div
                key={n.id}
                style={{
                  border: "1px solid #e5e7eb",
                  borderRadius: 10,
                  padding: 10,
                  marginTop: 8,
                  background: n.id === selectedFnId ? "#f3f4f6" : "white",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                  <div>
                    <div style={{ fontWeight: 700 }}>{n.name}</div>
                    <div style={{ fontFamily: "monospace", fontSize: 12, color: "#374151" }}>{n.function_name}</div>
                    <div style={{ fontSize: 12, color: "#6b7280" }}>status: {n.status}</div>
                  </div>
                  <button
                    onClick={() => deleteNode(n.id)}
                    disabled={busy}
                    style={{
                      borderRadius: 8,
                      border: "1px solid #ef4444",
                      background: "white",
                      color: "#ef4444",
                      padding: "6px 10px",
                      cursor: busy ? "not-allowed" : "pointer",
                      height: 34,
                    }}
                  >
                    Delete
                  </button>
                </div>

                <div style={{ display: "flex", gap: 8, marginTop: 8, flexWrap: "wrap" }}>
                  <button disabled={busy} onClick={() => setSelectedFnId(n.id)} style={{ padding: "6px 10px", borderRadius: 8 }}>
                    Select
                  </button>
                  <button disabled={busy} onClick={() => normalizeSpec(n.id)} style={{ padding: "6px 10px", borderRadius: 8 }}>
                    Normalize Spec
                  </button>
                  <button disabled={busy} onClick={() => generateCode(n.id)} style={{ padding: "6px 10px", borderRadius: 8 }}>
                    Generate Code
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => createTesterNode(n.id)}
                    style={{ padding: "6px 10px", borderRadius: 8 }}
                  >
                    Add Tester
                  </button>
                </div>
              </div>
            ))
          )}

          <hr style={{ margin: "16px 0" }} />

          <h2 style={{ marginTop: 0 }}>Tester Nodes</h2>
          {testerNodes.length === 0 ? (
            <div style={{ color: "#6b7280" }}>No tester nodes yet.</div>
          ) : (
            testerNodes.map((t) => (
              <div
                key={t.id}
                style={{
                  border: "1px solid #e5e7eb",
                  borderRadius: 10,
                  padding: 10,
                  marginTop: 8,
                  background: t.id === selectedTesterId ? "#f3f4f6" : "white",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                  <div>
                    <div style={{ fontWeight: 700 }}>{t.name}</div>
                    <div style={{ fontFamily: "monospace", fontSize: 12, color: "#374151" }}>{t.id}</div>
                    <div style={{ fontSize: 12, color: "#6b7280" }}>target: {t.target_node_id}</div>
                    <div style={{ fontSize: 12, color: "#6b7280" }}>status: {t.status}</div>
                  </div>
                  <button
                    onClick={() => deleteNode(t.id)}
                    disabled={busy}
                    style={{
                      borderRadius: 8,
                      border: "1px solid #ef4444",
                      background: "white",
                      color: "#ef4444",
                      padding: "6px 10px",
                      cursor: busy ? "not-allowed" : "pointer",
                      height: 34,
                    }}
                  >
                    Delete
                  </button>
                </div>

                <div style={{ display: "flex", gap: 8, marginTop: 8, flexWrap: "wrap" }}>
                  <button disabled={busy} onClick={() => setSelectedTesterId(t.id)} style={{ padding: "6px 10px", borderRadius: 8 }}>
                    Select
                  </button>
                  <button disabled={busy} onClick={() => generateTests(t.id)} style={{ padding: "6px 10px", borderRadius: 8 }}>
                    Generate Tests
                  </button>
                  <button disabled={busy} onClick={() => runTests(t.id)} style={{ padding: "6px 10px", borderRadius: 8 }}>
                    Run Tests
                  </button>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Middle: Spec */}
        <div style={{ border: "1px solid #e5e7eb", borderRadius: 12, padding: 12 }}>
          <h2 style={{ marginTop: 0 }}>Node Specification</h2>
          {!selectedFn ? (
            <div style={{ color: "#6b7280" }}>Select a function node to view its specification.</div>
          ) : (
            <SpecView node={selectedFn} />
          )}
        </div>

        {/* Right: Code + Tests */}
        <div style={{ border: "1px solid #e5e7eb", borderRadius: 12, padding: 12 }}>
          <h2 style={{ marginTop: 0 }}>Code & Test Results</h2>

          <div style={{ marginBottom: 12 }}>
            <div style={{ fontWeight: 700, marginBottom: 6 }}>Generated Code</div>
            <pre style={{ whiteSpace: "pre-wrap", background: "#111827", color: "#e5e7eb", padding: 12, borderRadius: 8 }}>
              {selectedFn?.generated_code || "No code yet. (Generate Code after Normalize Spec, or try directly.)"}
            </pre>
          </div>

          <div style={{ marginBottom: 12 }}>
            <div style={{ fontWeight: 700, marginBottom: 6 }}>Tests (for selected function)</div>
            <pre style={{ whiteSpace: "pre-wrap", background: "#111827", color: "#e5e7eb", padding: 12, borderRadius: 8 }}>
              {JSON.stringify(testerForSelectedFn?.generated_test_cases || [], null, 2)}
            </pre>
          </div>

          <div>
            <div style={{ fontWeight: 700, marginBottom: 6 }}>Last Test Run Result</div>
            <pre style={{ whiteSpace: "pre-wrap", background: "#111827", color: "#e5e7eb", padding: 12, borderRadius: 8 }}>
              {JSON.stringify(testerForSelectedFn?.last_run_result || {}, null, 2)}
            </pre>
          </div>
        </div>
      </div>

      <div style={{ marginTop: 12, color: "#6b7280", fontSize: 12 }}>
        Note: Normalize Spec / Generate Code / Generate Tests require an LLM provider (OpenAI for demo). If OpenAI key is
        not set, you can still create nodes and view the raw specification.
      </div>
    </div>
  );
}