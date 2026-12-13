import { createExpense } from "../src/api/createExpense";
import { setCurrentUserId } from "../src/hooks/useCurrentUser";

afterEach(() => vi.unstubAllGlobals());

test("creation uses the shared API client and current actor header", async () => {
  setCurrentUserId("11");
  const fetchMock = vi
    .fn()
    .mockResolvedValue({ ok: true, status: 201, json: async () => ({ id: 8 }) });
  vi.stubGlobal("fetch", fetchMock);
  const body = {
    description: "Taxi",
    amountCents: 600,
    payerId: 10,
    splits: [{ userId: 11, shareCents: 600 }],
  };
  expect(await createExpense(7, body)).toEqual({ id: 8 });
  const [url, options] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/groups\/7\/expenses$/);
  expect(options.method).toBe("POST");
  expect(options.headers.get("X-User-Id")).toBe("11");
  expect(JSON.parse(options.body)).toEqual(body);
});
