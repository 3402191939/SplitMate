import { afterEach, expect, it, vi } from "vitest";
import { ApiError } from "../src/api/client";
import { deleteExpense } from "../src/api/deleteExpense";

vi.mock("../src/hooks/useCurrentUser", () => ({ getCurrentUserId: () => "12" }));
afterEach(() => vi.unstubAllGlobals());

it("sends group-scoped DELETE with current identity and handles empty 204", async () => {
  const json = vi.fn(() => {
    throw new Error("204 has no body");
  });
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 204, json });
  vi.stubGlobal("fetch", fetchMock);
  await expect(deleteExpense(7, 42)).resolves.toBeUndefined();
  const [url, options] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/groups\/7\/expenses\/42$/);
  expect(options.method).toBe("DELETE");
  expect(options.headers.get("X-User-Id")).toBe("12");
  expect(options.body).toBeUndefined();
  expect(json).not.toHaveBeenCalled();
});

it.each([401, 404, 503])(
  "propagates HTTP %i so the dialog can retain the record",
  async (status) => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: false, status, text: async () => "Failed" }),
    );
    await expect(deleteExpense(7, 42)).rejects.toEqual(new ApiError(status, "Failed"));
  },
);

it("does not report success on a network error and supports an explicit retry", async () => {
  const fetchMock = vi
    .fn()
    .mockRejectedValueOnce(new TypeError("Network error"))
    .mockResolvedValueOnce({ ok: true, status: 204 });
  vi.stubGlobal("fetch", fetchMock);
  await expect(deleteExpense(7, 42)).rejects.toThrow("Network error");
  await expect(deleteExpense(7, 42)).resolves.toBeUndefined();
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

it.each([
  [0, 42],
  [7, -1],
  [1.5, 42],
  [7, Number.NaN],
])("rejects invalid IDs %s/%s without a request", async (groupId, expenseId) => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  await expect(deleteExpense(groupId, expenseId)).rejects.toThrow("Invalid");
  expect(fetchMock).not.toHaveBeenCalled();
});
