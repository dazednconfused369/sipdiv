/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#101B33",
        "ink-soft": "#1D2C4D",
        paper: "#F7F4EC",
        "paper-dim": "#EFEADA",
        marigold: "#D89B3C",
        "marigold-light": "#F0C888",
        sage: "#3F6B58",
        "sage-light": "#E7EFE9",
        rust: "#AC4A34",
        "rust-light": "#F5E4DF",
        line: "#DDD6C6",
      },
      fontFamily: {
        display: ["Fraunces", "serif"],
        sans: ["Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
}

