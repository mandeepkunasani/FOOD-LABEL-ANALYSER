import { describe, expect, it } from "vitest";
import { scoreColor, titleCase } from "./format";

describe("format helpers", () => {
  it("colours scores by band", () => {
    expect(scoreColor(95)).toBe("#1f9d55");
    expect(scoreColor(65)).toBe("#7cb342");
    expect(scoreColor(45)).toBe("#f2a516");
    expect(scoreColor(25)).toBe("#ef7d2d");
    expect(scoreColor(5)).toBe("#e5483b");
  });
  it("title-cases codes", () => {
    expect(titleCase("tree_nut")).toBe("Tree Nut");
  });
});
