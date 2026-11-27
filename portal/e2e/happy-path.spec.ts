import { expect, test } from "@playwright/test";

test("agent takes a new ticket, updates it, and opens approvals", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("luis.ortega@clouddesk.example");
  await page.getByLabel("Password").fill("desk");
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page.getByRole("heading", { name: "Billing queue" })).toBeVisible();
  await page.getByLabel("Status").selectOption("new");
  await page.getByRole("link", { name: "Invoice 10421 does not match the purchase order" }).click();

  await expect(page.getByRole("heading", { name: "Invoice 10421 does not match the purchase order" })).toBeVisible();
  await page.getByRole("button", { name: "Take ticket" }).click();
  await expect(page.getByText("Assigned to you")).toBeVisible();
  await expect(page.getByTestId("ticket-status")).toHaveText("Open");

  await page.getByLabel("Next status").selectOption("in_progress");
  await page.getByRole("button", { name: "Update status" }).click();
  await expect(page.getByTestId("ticket-status")).toHaveText("In Progress");

  await page.getByLabel("Comment").fill("Checking the purchase order.");
  await page.getByRole("button", { name: "Add comment" }).click();
  await expect(page.getByText("Checking the purchase order.")).toBeVisible();

  await page.getByRole("link", { name: "Approvals" }).click();
  await expect(page.getByRole("heading", { name: "Approvals" })).toBeVisible();
  await expect(page.getByText("No approval requests.")).toBeVisible();
  await expect(page.getByText(/assistant/i)).toHaveCount(0);
});
