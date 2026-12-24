/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        soc: {
          bg: "#050511",
          surface: "#0b0d1f",
          elevated: "#131633",
          border: "#252b5c",
          accent: "#00d4ff",
          ink: "#eef3ff",
          muted: "#8f99c9",
          blue: "#2f80ff",
          magenta: "#ff2e97",
          violet: "#9d4edd",
          rose: "#ff3377",
        },
      },
      boxShadow: {
        "soc-card": "0 8px 32px -8px rgba(0, 0, 0, 0.65), 0 0 0 1px rgba(37, 43, 92, 0.55)",
        "soc-glow": "0 0 24px -6px rgba(0, 212, 255, 0.35), 0 0 28px -10px rgba(255, 46, 151, 0.3)",
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Monaco", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
