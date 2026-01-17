// Treat server timestamps as UTC when no timezone is present.
export function parseServerDate(value: string | number | Date): Date {
  if (value instanceof Date) return value;

  if (typeof value === 'number') {
    return new Date(value);
  }

  if (typeof value === 'string') {
    // If the string already contains a timezone offset or Z, trust it.
    if (/[zZ]|[+\-]\d{2}:?\d{2}$/.test(value)) {
      return new Date(value);
    }
    // Otherwise, treat as UTC by appending Z
    return new Date(`${value}Z`);
  }

  return new Date(value);
}

export function formatDateTime(value: string | number | Date): string {
  const d = parseServerDate(value);
  return d.toLocaleString();
}

