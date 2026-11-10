import type { OperationsSummaryWindow } from "@eaos/api-client";

const percentFormatter = new Intl.NumberFormat("en-US", {
  style: "percent",
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

export function formatRate(rate: number | null): string {
  return rate === null ? "—" : percentFormatter.format(rate);
}

export function formatWindowLabel(window: OperationsSummaryWindow): string {
  return window === "7d" ? "Last 7 days" : "Last 30 days";
}

export function formatShortWindowLabel(window: OperationsSummaryWindow): string {
  return window === "7d" ? "7 Days" : "30 Days";
}

export function formatRefreshedAt(timestamp: number | undefined): string {
  if (!timestamp) {
    return "Not refreshed yet";
  }
  return new Date(timestamp).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function formatTrendTick(date: string): string {
  const parsed = new Date(`${date}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) {
    return date;
  }
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  }).format(parsed);
}

export function formatRecentRunTime(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return "Unknown";
  }
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(parsed);
}

export function formatTrendDate(date: string): string {
  const parsed = new Date(`${date}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) {
    return date;
  }
  return new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(parsed);
}

export function shortId(value: string, length = 8): string {
  return value.length > length ? value.slice(0, length) : value;
}
