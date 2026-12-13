import {
  displayExpenseDate,
  storedExpenseDate,
  todaySydney,
  validExpenseDate,
} from "../src/features/splitmate/expenseDate";

test("calendar dates validate leap years and do not shift with timezone", () => {
  expect(validExpenseDate("2024-02-29")).toBe(true);
  for (const value of ["2025-02-29", "2026-04-31", "2026-13-01", "0000-01-01", "2026-1-1", ""]) {
    expect(validExpenseDate(value)).toBe(false);
  }
  expect(displayExpenseDate("2024-02-29")).toBe("29/02/2024");
  expect(storedExpenseDate({ expenseDate: "2024-02-29", createdAt: "2026-10-13T23:30:00Z" })).toBe(
    "2024-02-29",
  );
  expect(storedExpenseDate({ createdAt: "2026-10-13T23:30:00Z" })).toBe("2026-10-14");
});

test("today follows Sydney midnight, including daylight saving", () => {
  vi.useFakeTimers();
  try {
    vi.setSystemTime(new Date("2026-10-13T12:59:59Z"));
    expect(todaySydney()).toBe("2026-10-13");
    vi.setSystemTime(new Date("2026-10-13T13:00:00Z"));
    expect(todaySydney()).toBe("2026-10-14");
    vi.setSystemTime(new Date("2026-07-13T14:00:00Z"));
    expect(todaySydney()).toBe("2026-07-14");
  } finally {
    vi.useRealTimers();
  }
});
