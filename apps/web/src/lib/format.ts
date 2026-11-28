const DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });
const DATE_TIME = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});
const COUNT = new Intl.NumberFormat("en-GB");

export function formatMoney(amount: string, currency: string): string {
  const [whole, fraction = ""] = amount.split(".");
  const negative = whole.startsWith("-");
  const digits = negative ? whole.slice(1) : whole;
  const grouped = digits.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const cents = fraction.padEnd(2, "0");
  return `${negative ? "-" : ""}${grouped}.${cents} ${currency}`;
}

export function formatQuantity(value: string): string {
  return value.includes(".") ? value.replace(/\.?0+$/, "") : value;
}

export function formatUnitPrice(value: string): string {
  const [whole, fraction = ""] = value.split(".");
  const significant = fraction.replace(/0+$/, "");
  return `${whole}.${significant.padEnd(2, "0")}`;
}

export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.split("-").map(Number);
  return DATE.format(new Date(Date.UTC(year, month - 1, day)));
}

export function formatDateTime(timestamp: string): string {
  return DATE_TIME.format(new Date(timestamp));
}

export function formatCount(value: number): string {
  return COUNT.format(value);
}

export function formatDuration(from: string, to: string): string {
  const seconds = Math.max(0, Math.round((Date.parse(to) - Date.parse(from)) / 1000));
  return seconds < 60 ? `${seconds} s` : `${Math.floor(seconds / 60)} min ${seconds % 60} s`;
}

export function daysUntil(timestamp: string, now: Date = new Date()): number {
  return Math.max(0, Math.ceil((Date.parse(timestamp) - now.getTime()) / 86_400_000));
}
