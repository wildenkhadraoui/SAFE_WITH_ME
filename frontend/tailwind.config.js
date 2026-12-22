/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        soc: {
          bg: "#f5f3fa",
          surface: "#ffffff",
          elevated: "#ede8f9",
          border: "#dcd4f0",
          accent: "#6b46d9",
          ink: "#1a1033",
          muted: "#5b5373",
          blue: "#0d74bd",
          rose: "#d03460",
        },
      },
      boxShadow: {
        "soc-card": "0 4px 20px -4px rgba(26, 16, 51, 0.06), 0 1px 3px rgba(107, 70, 217, 0.06)",
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Monaco", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
