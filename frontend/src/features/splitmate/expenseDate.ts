/** Date-only input/output: never parse a selected day as a UTC timestamp. */
export function todaySydney(): string {
  const parts = new Intl.DateTimeFormat("en-AU", {
    timeZone: "Australia/Sydney",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  return ["year", "month", "day"]
    .map((type) => parts.find((part) => part.type === type)?.value)
    .join("-");
}

export function validExpenseDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const [year, month, day] = value.split("-").map(Number);
  const date = new Date(0);
  date.setUTCFullYear(year, month - 1, day);
  return (
    year > 0 &&
    date.getUTCFullYear() === year &&
    date.getUTCMonth() === month - 1 &&
    date.getUTCDate() === day
  );
}

export function storedExpenseDate(expense: { expenseDate?: string; createdAt: string }): string {
  if (expense.expenseDate) return expense.expenseDate;
  const created = new Date(expense.createdAt);
  if (Number.isNaN(created.getTime())) return "";
  const parts = new Intl.DateTimeFormat("en-AU", {
    timeZone: "Australia/Sydney",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(created);
  return ["year", "month", "day"]
    .map((type) => parts.find((part) => part.type === type)?.value)
    .join("-");
}

export function displayExpenseDate(value: string): string {
  if (!validExpenseDate(value)) return "Date unavailable";
  const [year, month, day] = value.split("-");
  return `${day}/${month}/${year}`;
}
