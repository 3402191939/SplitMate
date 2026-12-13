export function parseAmount(value: string): number | null {
  if (!/^\d+(\.\d{1,2})?$/.test(value.trim())) return null;
  const [whole, fraction = ""] = value.trim().split(".");
  const cents = Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
  return Number.isSafeInteger(cents) && cents <= 2147483647 ? cents : null;
}

export function equalShares(amount: number, memberIds: number[]) {
  const ids = [...memberIds].sort((a, b) => a - b);
  return ids.map((userId, index) => ({
    userId,
    shareCents: Math.floor(amount / ids.length) + (index < amount % ids.length ? 1 : 0),
  }));
}
