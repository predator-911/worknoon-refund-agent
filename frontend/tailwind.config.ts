import type { Config } from "tailwindcss";
import tailwindAnimate from "tailwindcss-animate";
export default { darkMode: ["class"], content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"], theme: { extend: { colors: { ink: "#14291f", cream: "#f8f7f2", mint: "#d8eee2", coral: "#e87f63" }, boxShadow: { soft: "0 18px 55px rgba(20,41,31,.10)" } } }, plugins: [tailwindAnimate] } satisfies Config;
