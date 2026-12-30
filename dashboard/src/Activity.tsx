import type { Step } from "./api";
import { dateTime } from "./format";

const kindLabel: Record<Step["kind"], string> = {
  thought: "Agent",
  tool_call: "Tool call",
  tool_result: "Result",
};

export function Activity({
  steps,
  live,
}: Readonly<{ steps: Step[]; live: boolean }>) {
  return (
    <section className="panel" aria-label="Agent activity">
      <h2>Agent activity</h2>
      {live && (
        <p className="muted" role="status">
          The agent is working on this claim. Steps appear as it goes.
        </p>
      )}
      {steps.length === 0 ? (
        <p className="muted">No steps yet.</p>
      ) : (
        <ol className="steps">
          {steps.map((step) => (
            <li key={step.step_id} className={`step step-${step.kind}`}>
              <span className="step-kind">{kindLabel[step.kind]}</span>
              <time className="muted" dateTime={step.created_at}>
                {dateTime(step.created_at)}
              </time>
              <p className={step.kind === "thought" ? "" : "mono"}>
                {step.text}
              </p>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
