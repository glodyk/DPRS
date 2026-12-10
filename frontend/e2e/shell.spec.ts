import { expect, test } from "@playwright/test";

import { mockBackend } from "./fixtures";

const MODULES = [
  { href: "/", label: "Dashboard" },
  { href: "/input", label: "Document Input" },
  { href: "/processing", label: "Processing Center" },
  { href: "/documents", label: "Document Repository" },
  { href: "/review", label: "Document Review" },
  { href: "/reports", label: "Reporting & Export" },
  { href: "/settings", label: "Settings" },
];

test("all seven modules are reachable from the sidebar with a correct active state", async ({ page }) => {
  const unexpected = await mockBackend(page, "ok");
  await page.goto("/");
  const nav = page.getByRole("navigation", { name: "Modul DPRS" });
  for (const m of MODULES) {
    await nav.getByRole("link", { name: m.label }).click();
    await expect(page).toHaveURL(m.href);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(m.label);
    await expect(nav.locator('a[aria-current="page"]')).toHaveText(m.label);
    await expect(page.getByRole("navigation", { name: "Breadcrumb" })).toContainText(m.label);
  }
  expect(unexpected).toEqual([]);
});

test("header shows real API status: healthy", async ({ page }) => {
  await mockBackend(page, "ok");
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Aplikasi: Normal" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Database: Normal" })).toBeVisible();
  await expect(page.getByRole("button", { name: "OCR: Normal" })).toBeVisible();
  await expect(page.getByText("Instance 01a25b53")).toBeVisible();
  await expect(page.getByText("Backend v0.1.0 · API v1")).toBeVisible();
});

test("missing OCR language shows degraded, database stays normal", async ({ page }) => {
  await mockBackend(page, "degraded");
  await page.goto("/");
  await expect(page.getByRole("button", { name: "OCR: Terbatas" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Database: Normal" })).toBeVisible();
  await expect(page.getByText("Bahasa belum terpasang: ind").first()).toBeAttached();
});

test("database error (HTTP 503) is shown as failed", async ({ page }) => {
  await mockBackend(page, "db-error");
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Database: Gagal" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Aplikasi: Gagal" })).toBeVisible();
});

test("backend unavailable: no component is shown as normal, pages explain how to start it", async ({ page }) => {
  await mockBackend(page, "down");
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Aplikasi: Tidak terhubung" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Database: Tidak diketahui" })).toBeVisible();
  await expect(page.getByRole("button", { name: "OCR: Tidak diketahui" })).toBeVisible();
  await expect(page.getByText("Backend tidak terhubung")).toBeVisible();
  await expect(page.getByText("Normal")).toHaveCount(0);
  await page.goto("/settings");
  await expect(page.getByText("Backend tidak terhubung")).toBeVisible();
});

test("modules without an API show empty states and no fake figures", async ({ page }) => {
  await mockBackend(page, "ok");
  for (const path of ["/", "/processing", "/reports"]) {
    await page.goto(path);
    // Figures are "—" (no data), never numbers.
    await expect(page.getByText("Belum ada data", { exact: false }).first()).toBeVisible();
  }
  await page.goto("/documents");
  await expect(page.getByText("Belum ada dokumen di repository")).toBeVisible();
  await page.goto("/input");
  await expect(page.getByRole("button", { name: "Scan folder" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Masukkan ke DPRS" })).toBeDisabled();
});

test("file preview checks format locally and sends nothing", async ({ page }) => {
  const unexpected = await mockBackend(page, "ok");
  await page.goto("/input");
  await page.locator("#file-picker").setInputFiles([
    { name: "contoh.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.7 synthetic") },
    { name: "foto.jpg", mimeType: "image/jpeg", buffer: Buffer.from("x") },
  ]);
  await expect(page.getByRole("cell", { name: "contoh.pdf" })).toBeVisible();
  await expect(page.getByText("Format didukung", { exact: true })).toBeVisible();
  await expect(page.getByText("Format tidak didukung")).toBeVisible();
  expect(unexpected).toEqual([]);
});

test("unknown routes show a 404 inside the shell", async ({ page }) => {
  await mockBackend(page, "ok");
  await page.goto("/tidak-ada");
  await expect(page.getByText("Halaman tidak ditemukan").first()).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Modul DPRS" })).toBeVisible();
});

test("mobile: navigation opens as a drawer", async ({ page }) => {
  await mockBackend(page, "ok");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: "Buka menu navigasi" }).click();
  const drawer = page.getByRole("dialog", { name: "Navigasi" });
  await drawer.getByRole("link", { name: "Settings" }).click();
  await expect(page).toHaveURL("/settings");
  await expect(drawer).toBeHidden();
});
