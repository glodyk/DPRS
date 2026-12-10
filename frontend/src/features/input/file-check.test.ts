import { describe, expect, it } from "vitest";

import { checkFile, mergeSelection } from "./file-check";

describe("file check", () => {
  it("accepts PDF by extension or MIME type", () => {
    expect(checkFile({ name: "berkas.PDF", size: 10, type: "" })).toBe("supported");
    expect(checkFile({ name: "tanpa-ekstensi", size: 10, type: "application/pdf" })).toBe("supported");
  });

  it("rejects other formats and empty files", () => {
    expect(checkFile({ name: "scan.jpg", size: 10, type: "image/jpeg" })).toBe("unsupported");
    expect(checkFile({ name: "kosong.pdf", size: 0, type: "application/pdf" })).toBe("empty");
  });

  it("skips duplicates when files are added again", () => {
    const a = { name: "a.pdf", size: 1, type: "application/pdf" };
    const first = mergeSelection([], [a]);
    const second = mergeSelection(first, [a, { name: "b.txt", size: 2, type: "text/plain" }]);
    expect(second.map((f) => [f.name, f.status])).toEqual([
      ["a.pdf", "supported"],
      ["b.txt", "unsupported"],
    ]);
  });
});
