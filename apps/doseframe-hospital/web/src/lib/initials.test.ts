import { describe, expect, it } from "vitest";
import { initials } from "./initials";

describe("initials", () => {
  it("takes the first and last word", () => {
    expect(initials("Demo editor")).toBe("DE");
    expect(initials("Anna Maria Schmidt")).toBe("AS");
  });
  it("skips words that are not names", () => {
    expect(initials("Demo approver (physician)")).toBe("DA");
  });
  it("copes with one word and with nothing", () => {
    expect(initials("admin")).toBe("AD");
    expect(initials("  ")).toBe("?");
  });
});
