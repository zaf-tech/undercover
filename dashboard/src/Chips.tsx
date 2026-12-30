import type { DecisionKind, Status } from "./api";
import { decisionLabel, statusLabel } from "./format";

export function StatusChip({ status }: Readonly<{ status: Status }>) {
  return <span className={`chip status-${status}`}>{statusLabel[status]}</span>;
}

export function DecisionChip({
  decision,
}: Readonly<{ decision: DecisionKind }>) {
  return (
    <span className={`chip decision-${decision}`}>
      {decisionLabel[decision]}
    </span>
  );
}
