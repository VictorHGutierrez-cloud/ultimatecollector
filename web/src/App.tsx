import { useEffect, useMemo, useState } from "react";
import { fetchBriefing, fetchClients, fetchSchema, saveBriefing } from "./api";
import type { ClientRow, Field, SaveResult, Schema, Step } from "./types";

const FORM_STEP_IDS = ["story", "org", "assets", "scope"] as const;

function fieldValueLabel(field: Field, value: string): string {
  if (!value) return "—";
  if (field.kind === "choice" && field.choice_labels?.[value]) {
    return field.choice_labels[value];
  }
  return value;
}

export default function App() {
  const [schema, setSchema] = useState<Schema | null>(null);
  const [clients, setClients] = useState<ClientRow[]>([]);
  const [clientId, setClientId] = useState("");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [stepIndex, setStepIndex] = useState(0);
  const [loadError, setLoadError] = useState("");
  const [status, setStatus] = useState("");
  const [statusKind, setStatusKind] = useState<"ok" | "error" | "">("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState<SaveResult | null>(null);
  const [maxReached, setMaxReached] = useState(0);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [schemaData, clientRows] = await Promise.all([fetchSchema(), fetchClients()]);
        if (cancelled) return;
        setSchema(schemaData);
        setClients(clientRows);
        setAnswers(schemaData.empty_answers);
        if (clientRows.length) {
          setClientId(clientRows[0].id);
        }
      } catch (err) {
        if (!cancelled) {
          setLoadError(
            err instanceof Error
              ? err.message
              : "API unreachable. Start: python -m ultimate_collector.services.briefing_server",
          );
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!clientId || !schema) return;
    let cancelled = false;
    (async () => {
      try {
        const data = await fetchBriefing(clientId);
        if (cancelled) return;
        setAnswers({ ...schema.empty_answers, ...data.answers });
        setSaved(null);
        setStatus(
          data.exists
            ? `Loaded saved briefing${data.saved_at ? ` (${data.saved_at})` : ""}.`
            : "No saved briefing yet for this client.",
        );
        setStatusKind(data.exists ? "ok" : "");
      } catch (err) {
        if (!cancelled) {
          setStatus(err instanceof Error ? err.message : "Failed to load briefing");
          setStatusKind("error");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [clientId, schema]);

  const steps: Step[] = schema?.steps ?? [];
  const currentStep = steps[stepIndex];
  const selectedClient = clients.find((c) => c.id === clientId);

  const fieldsByStep = useMemo(() => {
    const map: Record<string, Field[]> = {};
    for (const field of schema?.fields ?? []) {
      (map[field.step] ||= []).push(field);
    }
    return map;
  }, [schema]);

  function setAnswer(key: string, value: string) {
    setAnswers((prev) => ({ ...prev, [key]: value }));
    setSaved(null);
  }

  function validateStep(stepId: string): string | null {
    if (stepId === "client") {
      return clientId ? null : "Select a client folder first.";
    }
    if (stepId === "review") return null;
    const fields = fieldsByStep[stepId] || [];
    for (const field of fields) {
      if (!field.required) continue;
      if (!(answers[field.key] || "").trim()) {
        return `Please fill: ${field.label}`;
      }
    }
    return null;
  }

  function goTo(index: number) {
    if (index < 0 || index >= steps.length) return;
    if (index > maxReached + 1) return;
    // validate current before moving forward
    if (index > stepIndex) {
      const err = validateStep(currentStep.id);
      if (err) {
        setStatus(err);
        setStatusKind("error");
        return;
      }
    }
    setStepIndex(index);
    setMaxReached((m) => Math.max(m, index));
    setStatus("");
    setStatusKind("");
  }

  function next() {
    goTo(stepIndex + 1);
  }

  function back() {
    goTo(stepIndex - 1);
  }

  async function onSave() {
    if (!clientId) return;
    for (const sid of FORM_STEP_IDS) {
      const err = validateStep(sid);
      if (err) {
        const idx = steps.findIndex((s) => s.id === sid);
        if (idx >= 0) setStepIndex(idx);
        setStatus(err);
        setStatusKind("error");
        return;
      }
    }
    setSaving(true);
    setStatus("Saving…");
    setStatusKind("");
    try {
      const result = await saveBriefing(clientId, answers);
      if (!result.ok) {
        setStatus(result.error || "Save failed");
        setStatusKind("error");
        setSaved(null);
        return;
      }
      setSaved(result);
      setStatus("Briefing saved.");
      setStatusKind("ok");
      setClients((rows) =>
        rows.map((r) => (r.id === clientId ? { ...r, has_briefing: true } : r)),
      );
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Save failed");
      setStatusKind("error");
    } finally {
      setSaving(false);
    }
  }

  async function copyPrompt() {
    const text = saved?.cursor_prompt;
    if (!text) {
      setStatus("Save the briefing first to generate the Cursor prompt.");
      setStatusKind("error");
      return;
    }
    await navigator.clipboard.writeText(text);
    setStatus("Cursor prompt copied.");
    setStatusKind("ok");
  }

  if (loadError) {
    return (
      <div className="error-banner">
        <h1>Briefing UI</h1>
        <p>{loadError}</p>
        <p style={{ opacity: 0.75, fontSize: "0.9rem" }}>
          In one terminal:{" "}
          <code>python -m ultimate_collector.services.briefing_server</code>
          <br />
          In another: <code>cd web && npm run dev</code>
        </p>
      </div>
    );
  }

  if (!schema || !currentStep) {
    return <div className="loading">Loading briefing studio…</div>;
  }

  return (
    <div className="app-shell">
      <aside className="side">
        <div className="brand">
          <div className="brand-mark" aria-hidden />
          <h1>Ultimate Collector</h1>
          <p>Wave 1 demo briefing — answer once, then inventory and seed with confidence.</p>
        </div>

        <ol className="steps">
          {steps.map((step, i) => {
            const done = i < stepIndex;
            const active = i === stepIndex;
            const locked = i > maxReached + 1;
            return (
              <li key={step.id}>
                <button
                  type="button"
                  className={`step-btn${active ? " active" : ""}${done ? " done" : ""}`}
                  disabled={locked}
                  onClick={() => goTo(i)}
                >
                  <span className="step-index">{done ? "✓" : i + 1}</span>
                  <span className="step-copy">
                    <strong>{step.title}</strong>
                    <span>{step.blurb}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ol>

        <div className="side-foot">
          Never paste API tokens or UI passwords here. Secrets stay in{" "}
          <code>clients/…/secrets/</code>.
        </div>
      </aside>

      <main className="main">
        <header className="main-head">
          <p className="eyebrow">Step {stepIndex + 1} of {steps.length}</p>
          <h2>{currentStep.title}</h2>
          <p>{currentStep.blurb}</p>
        </header>

        <section className="panel">
          {currentStep.id === "client" && (
            <div className="client-card field">
              <label htmlFor="client">Sandbox client folder</label>
              <p className="help">
                Create the folder first with the desktop app (“New client from token”), then pick it
                here.
              </p>
              <select
                id="client"
                className="client-select"
                value={clientId}
                onChange={(e) => {
                  setClientId(e.target.value);
                  setStepIndex(0);
                  setMaxReached(0);
                }}
              >
                {clients.length === 0 && <option value="">No clients found</option>}
                {clients.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.id})
                  </option>
                ))}
              </select>
              {selectedClient && (
                <span className={`badge${selectedClient.has_briefing ? "" : " warn"}`}>
                  {selectedClient.has_briefing ? "Briefing on file" : "No briefing yet"}
                </span>
              )}
            </div>
          )}

          {FORM_STEP_IDS.includes(currentStep.id as (typeof FORM_STEP_IDS)[number]) &&
            (fieldsByStep[currentStep.id] || []).map((field) => (
              <FieldBlock
                key={field.key}
                field={field}
                value={answers[field.key] || ""}
                onChange={(v) => setAnswer(field.key, v)}
              />
            ))}

          {currentStep.id === "review" && (
            <>
              <div className="review-list">
                <div className="review-item">
                  <dt>Client</dt>
                  <dd>
                    {selectedClient?.name || clientId} <code>{clientId}</code>
                  </dd>
                </div>
                {schema.fields.map((field) => (
                  <div className="review-item" key={field.key}>
                    <dt>{field.label}</dt>
                    <dd>{fieldValueLabel(field, answers[field.key] || "")}</dd>
                  </div>
                ))}
              </div>

              {saved?.ok && (
                <div className="success-box">
                  <strong>Saved</strong>
                  <code>{saved.md_path}</code>
                  <code>{saved.json_path}</code>
                  <pre className="prompt-box">{saved.cursor_prompt}</pre>
                </div>
              )}
            </>
          )}
        </section>

        <footer className="footer-nav">
          <p className={`status ${statusKind}`}>{status}</p>
          <div className="btn-row">
            <button type="button" className="btn btn-ghost" onClick={back} disabled={stepIndex === 0}>
              Back
            </button>
            {currentStep.id !== "review" ? (
              <button type="button" className="btn btn-primary" onClick={next} disabled={!clientId}>
                Continue
              </button>
            ) : (
              <>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={copyPrompt}
                  disabled={!saved?.cursor_prompt}
                >
                  Copy Cursor prompt
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={onSave}
                  disabled={saving || !clientId}
                >
                  {saving ? "Saving…" : "Save briefing"}
                </button>
              </>
            )}
          </div>
        </footer>
      </main>
    </div>
  );
}

function FieldBlock({
  field,
  value,
  onChange,
}: {
  field: Field;
  value: string;
  onChange: (v: string) => void;
}) {
  if (field.kind === "choice") {
    return (
      <div className="field">
        <label>{field.label}</label>
        {field.help && <p className="help">{field.help}</p>}
        <div className={`choice-grid${(field.choices?.length || 0) === 3 ? " cols-3" : ""}`}>
          {(field.choices || []).map((choice) => {
            const label = field.choice_labels?.[choice] || choice;
            return (
              <button
                key={choice}
                type="button"
                className={`choice${value === choice ? " selected" : ""}`}
                onClick={() => onChange(choice)}
              >
                <strong>{label}</strong>
                <span>{choice}</span>
              </button>
            );
          })}
        </div>
      </div>
    );
  }

  if (field.kind === "textbox") {
    return (
      <div className="field">
        <label htmlFor={field.key}>{field.label}</label>
        {field.help && <p className="help">{field.help}</p>}
        <textarea
          id={field.key}
          value={value}
          placeholder={field.placeholder}
          onChange={(e) => onChange(e.target.value)}
        />
      </div>
    );
  }

  return (
    <div className="field">
      <label htmlFor={field.key}>{field.label}</label>
      {field.help && <p className="help">{field.help}</p>}
      <input
        id={field.key}
        value={value}
        placeholder={field.placeholder}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}
