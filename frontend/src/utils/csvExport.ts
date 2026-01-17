export const exportToCSV = (data: any[], headers: string[], filename: string) => {
  const csvContent = [
    headers.join(','),
    ...data.map(row => headers.map(h => {
      const value = row[h];
      if (typeof value === 'string') return `"${value}"`;
      if (typeof value === 'number') return value.toFixed(2);
      return value || '';
    }).join(','))
  ].join('\n');

  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = `${filename}-${new Date().toISOString().split('T')[0]}.csv`;
  link.click();
};

export const formatCurrency = (value: number | undefined): string => {
  return value !== undefined ? `$${value.toFixed(2)}` : '$0.00';
};

export const formatPercent = (value: number | undefined): string => {
  return value !== undefined ? `${value.toFixed(1)}%` : '0.0%';
};
