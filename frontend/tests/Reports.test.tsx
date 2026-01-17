import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import Reports from '../src/pages/Reports';
import * as api from '../src/services/api';

// Mock the API
vi.mock('../src/services/api', () => ({
  reportsApi: {
    getMostFrequent: vi.fn(),
    getDeadStock: vi.fn(),
    getUnclassified: vi.fn(),
    exportToCSV: vi.fn(),
  },
}));

const renderWithRouter = (component: React.ReactElement) => {
  return render(<BrowserRouter>{component}</BrowserRouter>);
};

describe('Reports Page', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders without crashing', () => {
    vi.mocked(api.reportsApi.getMostFrequent).mockResolvedValue([]);
    renderWithRouter(<Reports />);
    expect(screen.getByText(/reports/i)).toBeInTheDocument();
  });

  it('loads most frequent report by default', async () => {
    const mockData = [
      { id: 1, title: 'Test Item', sku: 'TEST-001', usage_count: 10 },
    ];
    vi.mocked(api.reportsApi.getMostFrequent).mockResolvedValue(mockData);

    renderWithRouter(<Reports />);

    await waitFor(() => {
      expect(api.reportsApi.getMostFrequent).toHaveBeenCalledWith(20);
    });
  });

  it('handles API errors gracefully', async () => {
    vi.mocked(api.reportsApi.getMostFrequent).mockRejectedValue(
      new Error('API Error')
    );

    renderWithRouter(<Reports />);

    await waitFor(() => {
      expect(screen.getByText(/Error Loading Report/i)).toBeInTheDocument();
    });
  });
});
