/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        obsidian: "#080B14",
        navy: "#0C1120",
        panel: "#10172A",
        border: "#1E2942",
        electric: "#3B82F6",
        violet: "#8B5CF6",
      },
      boxShadow: {
        glow: "0 0 28px -6px rgba(59, 130, 246, 0.38)",
        "glow-purple": "0 0 28px -6px rgba(139, 92, 246, 0.38)",
        "glow-emerald": "0 0 24px -6px rgba(16, 185, 129, 0.35)",
      },
    },
  },
  plugins: [],
};
