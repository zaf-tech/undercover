import { useCallback } from "react";
import { Activity } from "./Activity";
import { api, type Claim, type Policy, type Step } from "./api";
import { DecisionChip, StatusChip } from "./Chips";
import { date, dateTime, humanize, money } from "./format";
import { usePolled } from "./hooks";
import { SignOff } from "./SignOff";

interface Loaded {
  claim: Claim;
  policy: Policy;
  steps: Step[];
}

// Keep polling after the decision too: the agent pays and finishes after it decides.
const always = () => true;

function DecisionPanel({ claim }: Readonly<{ claim: Claim }>) {
  const { decision, payment, signoff } = claim;
  if (!decision) {
    return (
      <section className="panel">
        <h2>Decision</h2>
        <p className="muted">The agent has not decided this claim yet.</p>
      </section>
    );
  }
  return (
    <section className="panel">
      <h2>Decision</h2>
      <p className="decision-line">
        <DecisionChip decision={decision.decision} />
        {decision.decision === "approve" && (
          <span className="payout mono">{money(decision.payout)}</span>
        )}
      </p>
      <p>{decision.reasons}</p>
      <dl>
        <dt>Policy section</dt>
        <dd>{decision.policy_section}</dd>
        <dt>Decided</dt>
        <dd>{dateTime(decision.decided_at)}</dd>
        {signoff && (
          <>
            <dt>Signed off</dt>
            <dd>
              {signoff.handler_name}, {dateTime(signoff.signed_at)}
            </dd>
          </>
        )}
        {decision.decision === "approve" && (
          <>
            <dt>Payment</dt>
            <dd>
              {payment
                ? `${money(payment.amount)} paid ${dateTime(payment.paid_at)}`
                : "Not paid"}
            </dd>
          </>
        )}
      </dl>
    </section>
  );
}

function ClaimDetails({
  claim,
  policy,
}: Readonly<{ claim: Claim; policy: Policy }>) {
  return (
    <>
      <section className="panel">
        <h2>Claim</h2>
        <dl>
          <dt>Customer</dt>
          <dd>{claim.customer_name}</dd>
          <dt>Type</dt>
          <dd>{humanize(claim.claim_type)}</dd>
          <dt>Incident</dt>
          <dd>
            {date(claim.incident_date)}, {claim.incident_location}
          </dd>
          <dt>Submitted</dt>
          <dd>{date(claim.submitted_on)}</dd>
        </dl>
        <h3>The customer's story</h3>
        <p className="story">{claim.story}</p>
      </section>
      <section className="panel">
        <h2>Items claimed</h2>
        <table>
          <tbody>
            {claim.items.map((item) => (
              <tr key={item.description}>
                <td>{item.description}</td>
                <td>{humanize(item.category)}</td>
                <td className="number mono">{money(item.amount)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row" colSpan={2}>
                Total claimed
              </th>
              <td className="number mono">{money(claim.amount_claimed)}</td>
            </tr>
          </tfoot>
        </table>
      </section>
      <section className="panel">
        <h2>Documents</h2>
        {claim.documents.map((doc) => (
          <article key={doc.name} className="document">
            <h3>
              {doc.name} <span className="muted">{humanize(doc.type)}</span>
            </h3>
            <p>{doc.content}</p>
          </article>
        ))}
      </section>
      <section className="panel">
        <h2>Policy</h2>
        <dl>
          <dt>Policy</dt>
          <dd className="mono">{policy.policy_id}</dd>
          <dt>Plan</dt>
          <dd>{policy.plan_limits.name}</dd>
          <dt>Add-ons</dt>
          <dd>
            {policy.add_on_details.map((a) => a.name).join(", ") || "None"}
          </dd>
          <dt>Trip</dt>
          <dd>
            {policy.trip.destination}, {date(policy.trip.departs_on)} to{" "}
            {date(policy.trip.returns_on)}
          </dd>
          <dt>Trip cost</dt>
          <dd className="mono">{money(policy.trip.trip_cost)}</dd>
          <dt>Travelers</dt>
          <dd>{policy.travelers.join(", ")}</dd>
          <dt>Bought</dt>
          <dd>{date(policy.purchased_on)}</dd>
        </dl>
      </section>
    </>
  );
}

export function ClaimPage({ claimId }: Readonly<{ claimId: string }>) {
  const load = useCallback(async (): Promise<Loaded> => {
    const [claim, steps] = await Promise.all([
      api.claim(claimId),
      api.steps(claimId),
    ]);
    return { claim, steps, policy: await api.policy(claim.policy_id) };
  }, [claimId]);
  const { data, error, reload } = usePolled(load, always);

  if (!data) return <p role="status">{error ?? "Loading the claim"}</p>;
  const { claim, policy, steps } = data;

  return (
    <>
      <p>
        <a href="#/">Back to the queue</a>
      </p>
      <h1>
        <span className="mono">{claim.claim_id}</span> {claim.summary}
      </h1>
      <p className="claim-meta">
        <StatusChip status={claim.status} />
        <span className="mono">{money(claim.amount_claimed)}</span> claimed
      </p>
      <div className="columns">
        <div>
          {claim.status === "awaiting_signoff" && claim.decision && (
            <SignOff
              claimId={claim.claim_id}
              payout={claim.decision.payout}
              onDone={reload}
            />
          )}
          <DecisionPanel claim={claim} />
          <Activity steps={steps} live={claim.status === "in_progress"} />
        </div>
        <div>
          <ClaimDetails claim={claim} policy={policy} />
        </div>
      </div>
    </>
  );
}
