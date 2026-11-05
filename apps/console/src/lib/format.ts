const dateTimeFormatter = new Intl.DateTimeFormat("en", {
  day: "numeric",
  month: "short",
  year: "numeric",
});

const compactNumberFormatter = new Intl.NumberFormat("en", {
  notation: "compact",
  maximumFractionDigits: 1,
});

export function formatDate(value: string | null): string {
  if (!value) {
    return "Not reviewed";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "Unknown date";
  }
  return dateTimeFormatter.format(date);
}

export function formatCompactNumber(value: number): string {
  return compactNumberFormatter.format(value);
}

export function formatLatency(milliseconds: number): string {
  if (milliseconds < 1) {
    return "<1 ms";
  }
  return `${Math.round(milliseconds)} ms`;
}
