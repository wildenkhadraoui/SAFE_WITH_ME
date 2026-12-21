import "@testing-library/jest-dom/vitest";

// jsdom does not implement ResizeObserver, required by Recharts ResponsiveContainer.
if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}
