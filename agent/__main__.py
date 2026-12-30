"""Run the UnderCover Agent: uv run -m agent [CLAIM_ID ...]

With no claim ids it works every waiting claim in queue order.
"""

import sys
import uuid

from agent.main import backend, run


def main(claim_ids: list[str]) -> None:
    with backend() as client:
        queue = client.get("/api/claims").raise_for_status().json()
    status = {claim["claim_id"]: claim["status"] for claim in queue}
    if not claim_ids:
        claim_ids = [c for c, s in status.items() if s == "waiting"]
        print(f"{len(claim_ids)} claims waiting")
    for claim_id in claim_ids:
        if status.get(claim_id) not in ("waiting", "in_progress"):
            print(f"{claim_id}: {status.get(claim_id, 'not found')}, so skipped")
            continue
        print(f"{claim_id}: working")
        print(f"{claim_id}: {run(claim_id, f'{claim_id}-{uuid.uuid4().hex[:8]}')}")


if __name__ == "__main__":
    main(sys.argv[1:])
