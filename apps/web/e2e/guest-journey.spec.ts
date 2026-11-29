import { expect, test } from "@playwright/test";

test("a visitor tries the demo, keeps their work and comes back", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Server is up")).toBeVisible({ timeout: 90_000 });
  await page.getByRole("button", { name: "Try it without signing up" }).click();

  await expect(page).toHaveURL(/\/documents$/);
  await expect(page.getByText(/You are trying Invoice Agent as a guest/)).toBeVisible();
  await page.getByRole("link", { name: "034.pdf" }).click();

  await expect(page.getByText("Total does not add up")).toBeVisible();
  await expect(page.getByRole("definition").filter({ hasText: "517.41 USD" })).toHaveAttribute(
    "data-severity",
    "error",
  );
  await expect(page.getByRole("img", { name: /034\.pdf, page 1 of/ })).toBeVisible();

  await page.getByRole("button", { name: "Edit" }).click();
  await page.getByLabel("Tax rate %").fill("6.25");
  await page.getByLabel("Total", { exact: true }).fill("497.41");
  await page.getByRole("button", { name: "Save and check again" }).click();
  await expect(page.getByText("Every check passed")).toBeVisible();
  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("Approved and ready to export.")).toBeVisible();

  await page.getByRole("link", { name: "Prices" }).click();
  await expect(page.getByText("A1 poster, satin")).toBeVisible();

  await page.getByRole("link", { name: "Documents" }).click();
  await page.getByRole("link", { name: "047.pdf" }).click();
  await expect(page.getByText("Possibly a duplicate")).toBeVisible();
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Delete document" }).click();
  await expect(page).toHaveURL(/\/documents$/);
  await expect(page.getByRole("link", { name: "047.pdf" })).toHaveCount(0);

  await page.getByRole("link", { name: "Create an account" }).click();
  const email = `e2e-${Date.now()}@example.com`;
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("long enough password");
  await page.getByRole("button", { name: "Create account" }).click();

  await expect(page).toHaveURL(/\/documents$/);
  await expect(page.getByText(email)).toBeVisible();
  await expect(page.getByText(/as a guest/)).toHaveCount(0);

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/$/);
  await page.goto("/documents");
  await expect(page).toHaveURL(/\/$/);

  await page.getByRole("link", { name: "Sign in" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("long enough password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("link", { name: "034.pdf" })).toBeVisible();
});
