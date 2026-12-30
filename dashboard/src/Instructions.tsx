import { api } from "./api";
import { usePolled } from "./hooks";

const never = () => false;

export function Instructions() {
  const { data, error } = usePolled(api.instructions, never);
  return (
    <>
      <h1>Agent instructions</h1>
      <p className="muted">
        What the UnderCover Agent reads before it works each claim. Read only.
      </p>
      <section className="panel">
        {data ? (
          <pre className="instructions">{data.text}</pre>
        ) : (
          <p role="status">{error ?? "Loading the instructions"}</p>
        )}
      </section>
    </>
  );
}
