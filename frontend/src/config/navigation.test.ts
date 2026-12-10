import { describe, expect, it } from "vitest";

import { NAV_ITEMS, findNavItem, isActive, navItem } from "./navigation";

describe("navigation", () => {
  it("has the seven modules in order with unique routes", () => {
    expect(NAV_ITEMS.map((i) => i.id)).toEqual([
      "dashboard",
      "input",
      "processing",
      "documents",
      "review",
      "reports",
      "settings",
    ]);
    expect(new Set(NAV_ITEMS.map((i) => i.href)).size).toBe(7);
  });

  it("matches the dashboard only on /", () => {
    expect(isActive("/", "/")).toBe(true);
    expect(isActive("/input", "/")).toBe(false);
  });

  it("matches a module and its sub-pages, not look-alike prefixes", () => {
    expect(isActive("/documents", "/documents")).toBe(true);
    expect(isActive("/documents/0193b7a2", "/documents")).toBe(true);
    expect(isActive("/documentsx", "/documents")).toBe(false);
  });

  it("finds the active module for breadcrumb and title", () => {
    expect(findNavItem("/review/abc")?.id).toBe("review");
    expect(findNavItem("/does-not-exist")).toBeUndefined();
    expect(navItem("settings").href).toBe("/settings");
  });
});
