import { api, type QueueItem, type Status } from "./api";
import { DecisionChip, StatusChip } from "./Chips";
import { date, humanize, money, statusLabel } from "./format";
import { usePolled } from "./hooks";

const STATUSES: Status[] = [
  "waiting",
  "in_progress",
  "awaiting_signoff",
  "decided",
];

const always = () => true;

function Outcome({ claim }: Readonly<{ claim: QueueItem }>) {
  if (!claim.decision) return null;
  return (
    <>
      <DecisionChip decision={claim.decision} />
      {claim.decision === "approve" && claim.payout !== null && (
        <span className="mono"> {money(claim.payout)}</span>
      )}
    </>
  );
}

export function Queue() {
  const { data: claims, error } = usePolled(api.claims, always);

  if (!claims) return <p role="status">{error ?? "Loading the queue"}</p>;

  return (
    <>
      <h1>Claims queue</h1>
      <section className="tiles" aria-label="Claims by status">
        {STATUSES.map((status) => (
          <div key={status} className={`tile tile-${status}`}>
            <span className="tile-count mono">
              {claims.filter((c) => c.status === status).length}
            </span>
            <span>{statusLabel[status]}</span>
          </div>
        ))}
      </section>
      <section className="panel">
        <table>
          <thead>
            <tr>
              <th>Claim</th>
              <th>Customer</th>
              <th>Type</th>
              <th>Summary</th>
              <th>Submitted</th>
              <th className="number">Claimed</th>
              <th>Status</th>
              <th>Decision</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((claim) => (
              <tr key={claim.claim_id}>
                <td className="nowrap">
                  <a className="mono" href={`#/claims/${claim.claim_id}`}>
                    {claim.claim_id}
                  </a>
                </td>
                <td>{claim.customer_name}</td>
                <td>{humanize(claim.claim_type)}</td>
                <td>{claim.summary}</td>
                <td className="nowrap">{date(claim.submitted_on)}</td>
                <td className="number mono">{money(claim.amount_claimed)}</td>
                <td>
                  <StatusChip status={claim.status} />
                </td>
                <td className="nowrap">
                  <Outcome claim={claim} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
