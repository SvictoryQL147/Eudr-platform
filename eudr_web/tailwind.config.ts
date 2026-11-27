import type { Config } from "tailwindcss";
import animate from "tailwindcss-animate";

// shadcn/ui-style theme: semantic colours come from CSS variables in
// globals.css, so the whole look can be re-branded in one place.
const MOSS = { 50: "#eff5f0", 100: "#dbe9de", 200: "#b9d3bf", 300: "#8fb69a", 400: "#629475", 500: "#3f7a55", 600: "#326446", 700: "#2a5139", 800: "#234231", 900: "#1d3628" };
const OCHRE = { 50: "#faf5ea", 100: "#f2e6c9", 200: "#e5cc94", 300: "#d4ad5e", 400: "#c09238", 500: "#a87a22", 600: "#8c631a", 700: "#704e17", 800: "#5c4017", 900: "#4c3516" };
const SIENNA = { 50: "#f9f1ec", 100: "#f0dccf", 200: "#e1b8a0", 300: "#cf9070", 400: "#bc6f4b", 500: "#a65a37", 600: "#8b4a2e", 700: "#713d28", 800: "#5c3324", 900: "#4b2b20" };
const BRICK = { 50: "#f9efed", 100: "#f1d8d3", 200: "#e3b1a8", 300: "#d18576", 400: "#bd5f4d", 500: "#a8442f", 600: "#8f3826", 700: "#762f22", 800: "#61281f", 900: "#50231c" };
const SLATE = { 50: "#f1f4f6", 100: "#dde4e9", 200: "#bccad3", 300: "#94a9b6", 400: "#6d8797", 500: "#526c7c", 600: "#435867", 700: "#384955", 800: "#2f3d47", 900: "#29343c" };
const PLUM = { 50: "#f5f1f5", 100: "#e8dee8", 200: "#d1bdd1", 300: "#b495b3", 400: "#977194", 500: "#7d5879", 600: "#684965", 700: "#563d53", 800: "#473446", 900: "#3c2d3b" };

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    container: { center: true, padding: "1rem", screens: { "2xl": "1400px" } },
    extend: {
      colors: {
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        primary: { DEFAULT: "hsl(var(--primary))", foreground: "hsl(var(--primary-foreground))" },
        secondary: { DEFAULT: "hsl(var(--secondary))", foreground: "hsl(var(--secondary-foreground))" },
        destructive: { DEFAULT: "hsl(var(--destructive))", foreground: "hsl(var(--destructive-foreground))" },
        muted: { DEFAULT: "hsl(var(--muted))", foreground: "hsl(var(--muted-foreground))" },
        accent: { DEFAULT: "hsl(var(--accent))", foreground: "hsl(var(--accent-foreground))" },
        popover: { DEFAULT: "hsl(var(--popover))", foreground: "hsl(var(--popover-foreground))" },
        card: { DEFAULT: "hsl(var(--card))", foreground: "hsl(var(--card-foreground))" },
        sidebar: {
          DEFAULT: "hsl(var(--sidebar))",
          foreground: "hsl(var(--sidebar-foreground))",
          muted: "hsl(var(--sidebar-muted))",
          accent: "hsl(var(--sidebar-accent))",
          border: "hsl(var(--sidebar-border))",
        },
        brand: {
          50: "#eff4f1", 100: "#d9e5de", 200: "#b3cbbd", 300: "#86aa95", 400: "#5a866d",
          500: "#3a6a51", 600: "#2a5642", 700: "#1e4a3a", 800: "#183b2f", 900: "#132f26", 950: "#0b1d17",
        },
        // Status colours, re-tuned so the whole app reads calm: moss for
        // pass, ochre for warning, brick for failure. Components keep using
        // the familiar names (emerald/green, amber/orange, red).
        emerald: MOSS,
        green: MOSS,
        amber: OCHRE,
        yellow: OCHRE,
        orange: SIENNA,
        red: BRICK,
        sky: SLATE,
        violet: PLUM,
      },
      borderRadius: { lg: "var(--radius)", md: "calc(var(--radius) - 2px)", sm: "calc(var(--radius) - 4px)" },
      fontFamily: {
        sans: ["IBM Plex Sans", "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Roboto", "Arial", "sans-serif"],
        display: ['"Source Serif 4"', "Georgia", "ui-serif", "serif"],
        serif: ['"Source Serif 4"', "Georgia", "ui-serif", "serif"],
        mono: ["IBM Plex Mono", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      boxShadow: {
        card: "none",
        pop: "0 10px 38px -10px rgba(22,23,24,.30), 0 10px 20px -15px rgba(22,23,24,.18)",
      },
      keyframes: {
        "fade-up": { from: { opacity: "0", transform: "translateY(4px)" }, to: { opacity: "1", transform: "none" } },
        float: { "0%,100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-8px)" } },
        draw: { from: { strokeDashoffset: "600" }, to: { strokeDashoffset: "0" } },
        "pulse-soft": { "0%,100%": { opacity: "1" }, "50%": { opacity: ".45" } },
        scan: { "0%": { transform: "translateY(-10%)" }, "100%": { transform: "translateY(110%)" } },
        shimmer: { from: { backgroundPosition: "200% 0" }, to: { backgroundPosition: "-200% 0" } },
        marquee: { from: { transform: "translateX(0)" }, to: { transform: "translateX(-50%)" } },
        "dash-flow": { to: { strokeDashoffset: "-40" } },
        "blur-in": { from: { opacity: "0", filter: "blur(12px)", transform: "translateY(18px)" }, to: { opacity: "1", filter: "blur(0)", transform: "none" } },
        "ping-slow": { "0%": { transform: "scale(1)", opacity: ".7" }, "100%": { transform: "scale(2.6)", opacity: "0" } },
        aurora: { "0%,100%": { transform: "translate(0,0) rotate(0deg)" }, "50%": { transform: "translate(4%,-3%) rotate(8deg)" } },
      },
      animation: {
        "fade-up": "fade-up .25s ease-out",
        float: "float 6s ease-in-out infinite",
        draw: "draw 2.4s ease-out forwards",
        "pulse-soft": "pulse-soft 2.4s ease-in-out infinite",
        scan: "scan 4.5s linear infinite",
        shimmer: "shimmer 8s linear infinite",
        marquee: "marquee 38s linear infinite",
        "dash-flow": "dash-flow 1.2s linear infinite",
        "blur-in": "blur-in .9s cubic-bezier(.2,.7,.2,1) both",
        "ping-slow": "ping-slow 2.4s cubic-bezier(0,0,.2,1) infinite",
        "spin-slow": "spin 28s linear infinite",
        aurora: "aurora 18s ease-in-out infinite",
      },
    },
  },
  plugins: [animate],
};
export default config;
