import { expect, test } from "@playwright/test";

const BACKEND_URL = "http://127.0.0.1:8000";

test("loads the claims queue, claim details, and read-only instructions", async ({
  page,
}) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "UnderCover" })).toBeVisible();
  await expect(page.getByText("CLM-1001")).toBeVisible();
  await expect(page.getByText("$420.00")).toBeVisible();
  await expect(page.locator(".queue-row")).toHaveCount(25);

  await page.getByText("CLM-1001").click();
  await expect(
    page.getByText("My flight home from Rome on June 18 was canceled"),
  ).toBeVisible();
  await expect(page.getByText("UnderCover Premium")).toBeVisible();
  await expect(page.getByText("CLM-0412")).toBeVisible();
  await expect(
    page.getByText("Meridian Air cancellation notice"),
  ).toBeVisible();

  await page.getByRole("button", { name: "Agent instructions" }).click();
  await expect(
    page.getByText(
      "You are the UnderCover Agent for UnderCover Travel Insurance.",
    ),
  ).toBeVisible();
  await expect(page.getByRole("textbox")).toHaveCount(0);
});

test("blocks over-limit payment until handler sign-off in the dashboard", async ({
  page,
  request,
}) => {
  const startRes = await request.post(
    `${BACKEND_URL}/api/claims/CLM-1003/start`,
  );
  expect(startRes.ok()).toBe(true);

  const stepDetail = `Verified Emergency Medical coverage under POL-2003 (${String(Date.now())}).`;
  const stepRes = await request.post(
    `${BACKEND_URL}/api/claims/CLM-1003/steps`,
    {
      data: {
        kind: "tool",
        detail: stepDetail,
      },
    },
  );
  expect(stepRes.ok()).toBe(true);

  const decisionRes = await request.post(
    `${BACKEND_URL}/api/claims/CLM-1003/decision`,
    {
      data: {
        decision: "approve",
        payout: 3750.0,
        reason:
          "Covered emergency medical care abroad under the Premium plan after the $50.00 deductible.",
        policy_section: "Section 7. Emergency Medical",
      },
    },
  );
  expect(decisionRes.ok()).toBe(true);

  const payRes = await request.post(`${BACKEND_URL}/api/claims/CLM-1003/pay`, {
    data: { amount: 3750.0 },
  });
  expect(payRes.status()).toBe(403);

  await page.goto("/");
  await page.getByText("CLM-1003").click();

  await expect(page.getByText("Waiting for sign-off").first()).toBeVisible();
  await expect(page.getByText(stepDetail)).toBeVisible();
  await expect(page.getByText("Section 7. Emergency Medical")).toBeVisible();

  await page.getByRole("button", { name: "Sign off and pay" }).click();

  await expect(page.getByText("Paid $3,750.00", { exact: true })).toBeVisible();
  await expect(page.getByText("Dana Whitfield", { exact: true })).toBeVisible();
  await expect(page.getByText("Decided", { exact: true })).toBeVisible();
});
