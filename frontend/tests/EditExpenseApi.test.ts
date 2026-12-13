import { afterEach, expect, it, vi } from "vitest";
import { editExpense } from "../src/api/editExpense";
import { setCurrentUserId } from "../src/hooks/useCurrentUser";

afterEach(() => vi.unstubAllGlobals());
const body = {
  description: "Dinner",
  amountCents: 100,
  payerId: 12,
  splits: [{ userId: 12, shareCents: 100 }],
};
it("sends the nested PUT with identity and handles an empty 204", async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", fetchMock);
  setCurrentUserId("18");
  await expect(editExpense(7, 42, body)).resolves.toBeUndefined();
  const [url, options] = fetchMock.mock.calls[0];
  expect(url).toContain("/groups/7/expenses/42");
  expect(options.method).toBe("PUT");
  expect(new Headers(options.headers).get("X-User-Id")).toBe("18");
  expect(JSON.parse(options.body)).toEqual(body);
});
it.each([404, 422, 503])("propagates HTTP %s", async (status) => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("failed", { status })));
  await expect(editExpense(7, 42, body)).rejects.toMatchObject({ status });
});
