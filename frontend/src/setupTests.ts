import '@testing-library/jest-dom';

// Polyfill ResizeObserver for jsdom test environment
globalThis.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
};
