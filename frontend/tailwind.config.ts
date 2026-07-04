import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "#07111f",
        foreground: "#e5edf7",
        surface: "#0f1a2b",
        accent: "#62e4c5",
        accentAlt: "#8fb9ff"
      },
      boxShadow: {
        glow: "0 0 40px rgba(98, 228, 197, 0.15)"
      }
    }
  },
  plugins: []
};

export default config;

