# Frontend Tests

Isolated test suite using Vitest + React Testing Library.

## Setup

Tests use Vitest (Vite-native testing framework) with:
- `@testing-library/react` - React component testing
- `@testing-library/jest-dom` - DOM matchers
- `jsdom` - Browser environment simulation

## Running Tests

```bash
npm test          # Watch mode
npm run test:run  # Single run
npm run test:ui   # UI mode
```

## Test Structure

- `tests/` - Isolated test directory
- `tests/setup.ts` - Test configuration (matchMedia mock, cleanup)
- `tests/*.test.tsx` - Test files

## Current Coverage

- `Reports.test.tsx` - Reports page rendering, API integration, error handling
