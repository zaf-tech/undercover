import { useState } from "react";
import { api } from "./api";
import { money } from "./format";
import { usePolled } from "./hooks";

const never = () => false;

export function SignOff({
  claimId,
  payout,
  onDone,
}: Readonly<{ claimId: string; payout: number; onDone: () => void }>) {
  const { data: handlers } = usePolled(api.handlers, never);
  const [handlerId, setHandlerId] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  const signOff = async () => {
    setBusy(true);
    setError(undefined);
    try {
      await api.signOff(claimId, handlerId);
      await api.pay(claimId, payout);
      onDone();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel signoff" aria-label="Sign-off">
      <h2>Sign-off needed</h2>
      <p>
        The agent approved a payout of {money(payout)}, which is over the
        $1,000.00 approval limit. A handler must sign off before it is paid.
      </p>
      <label htmlFor="handler">Handler</label>
      <div className="signoff-row">
        <select
          id="handler"
          value={handlerId}
          onChange={(event) => {
            setHandlerId(event.target.value);
          }}
        >
          <option value="">Choose a handler</option>
          {handlers?.map((handler) => (
            <option key={handler.handler_id} value={handler.handler_id}>
              {handler.name}, {handler.role}
            </option>
          ))}
        </select>
        <button
          type="button"
          disabled={!handlerId || busy}
          onClick={() => void signOff()}
        >
          Sign off and pay {money(payout)}
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
