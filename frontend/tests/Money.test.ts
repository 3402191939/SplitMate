import { describe, expect, it } from "vitest";
import { amountInput, parseAmountCents } from "../src/features/splitmate/expense-actions/money";

describe("integer cents", () => {
  it.each([
    ["0.29", 29],
    ["12.34", 1234],
    ["1", 100],
    [" 1.2 ", 120],
    ["21474836.47", 2147483647],
  ])("parses %s exactly", (input, expected) => {
    expect(parseAmountCents(String(input))).toBe(expected);
  });
  it.each(["", "0", "-1", "1.001", "1e2", "Infinity", "1,000", "21474836.48", "0x10"])(
    "rejects invalid input %s",
    (input) => {
      expect(parseAmountCents(input)).toBeNull();
    },
  );
  it("formats the original integer cents for input", () => {
    expect(amountInput(1001)).toBe("10.01");
  });
});
