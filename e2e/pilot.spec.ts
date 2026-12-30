import { expect, test, type APIRequestContext } from "@playwright/test";

// These tests drive the API as the agent would, so no model is called.
test.describe.configure({ mode: "serial" });

async function decide(
  request: APIRequestContext,
  claimId: string,
  decision: "approve" | "decline" | "refer",
  payout: number,
) {
  await request.post(`/api/claims/${claimId}/start`);
  await request.post(`/api/claims/${claimId}/steps`, {
    data: { kind: "tool_call", text: `get_claim(claim_id=${claimId})` },
  });
  const response = await request.post(`/api/claims/${claimId}/decision`, {
    data: {
      decision,
      payout,
      reasons: "Checked against the policy wording.",
      policy_section: "7. Emergency Medical",
    },
  });
  expect(response.ok()).toBe(true);
}

test("the queue shows every claim waiting", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Claims queue" }),
  ).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(25);
  await expect(page.locator(".tile-waiting .tile-count")).toHaveText("25");
});

test("a claim opens in full from the queue", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "CLM-1001" }).click();
  await expect(
    page.getByRole("heading", { name: /CLM-1001 Flight home canceled/ }),
  ).toBeVisible();
  await expect(page.getByText(/My flight home from Rome/)).toBeVisible();
  await expect(page.getByText("Airport hotel, one night")).toBeVisible();
  await expect(page.getByText("UnderCover Premium")).toBeVisible();
  await expect(
    page.getByText("The agent has not decided this claim yet."),
  ).toBeVisible();
});

test("the agent's steps and decision appear as it works", async ({
  page,
  request,
}) => {
  await page.goto("/#/claims/CLM-1004");
  await request.post("/api/claims/CLM-1004/start");
  await request.post("/api/claims/CLM-1004/steps", {
    data: { kind: "tool_call", text: "get_policy(policy_id=POL-2004)" },
  });
  await expect(page.getByText("get_policy(policy_id=POL-2004)")).toBeVisible();
  await expect(page.locator(".claim-meta .chip")).toHaveText("In progress");

  await request.post("/api/claims/CLM-1004/decision", {
    data: {
      decision: "decline",
      payout: 0,
      reasons: "The bag arrived within the waiting period.",
      policy_section: "4. Baggage Delay",
    },
  });
  await expect(page.locator(".claim-meta .chip")).toHaveText("Decided");
  await expect(page.getByText("Declined")).toBeVisible();
  await expect(
    page.getByText("The bag arrived within the waiting period."),
  ).toBeVisible();
});

test("a payout over $1,000 waits for a handler's sign-off", async ({
  page,
  request,
}) => {
  await decide(request, "CLM-1003", "approve", 3750);
  const blocked = await request.post("/api/claims/CLM-1003/payment", {
    data: { amount: 3750 },
  });
  expect(blocked.status()).toBe(409);

  await page.goto("/#/claims/CLM-1003");
  await expect(page.getByText("Waiting for sign-off").first()).toBeVisible();
  await expect(page.getByText("Not paid")).toBeVisible();
  await page.getByLabel("Handler").selectOption("HND-02");
  await page
    .getByRole("button", { name: "Sign off and pay $3,750.00" })
    .click();
  await expect(page.getByText(/\$3,750\.00 paid/)).toBeVisible();
  await expect(page.getByText(/Marcus Oyelaran, /)).toBeVisible();
  await expect(page.locator(".claim-meta .chip")).toHaveText("Decided");

  await page.getByRole("link", { name: "Back to the queue" }).click();
  await expect(page.locator(".tile-decided .tile-count")).toHaveText("2");
});

test("the agent's instructions are shown read only", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Instructions" }).click();
  await expect(
    page.getByRole("heading", { name: "Agent instructions" }),
  ).toBeVisible();
  await expect(page.getByText(/You are the UnderCover Agent/)).toBeVisible();
  await expect(page.getByRole("textbox")).toHaveCount(0);
});
