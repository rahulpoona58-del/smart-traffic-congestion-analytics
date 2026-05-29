/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Sophisticated premium slate and dark glass colorways
        brand: {
          bg: "#0A0F1D",         // Very dark navy-slate
          card: "rgba(16, 24, 48, 0.7)", // Deep glass card backing
          border: "rgba(255, 255, 255, 0.08)",
          accent: "#4F46E5",     // Indigo
          glow: "rgba(79, 70, 229, 0.15)"
        },
        traffic: {
          low: "#10B981",        // Emerald Green
          medium: "#F59E0B",     // Amber
          high: "#F97316",       // Orange
          critical: "#EF4444"    // Rose Red
        }
      },
      fontFamily: {
        sans: ['Outfit', 'Inter', 'system-ui', 'sans-serif'],
      },
      backdropBlur: {
        xs: '2px',
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'glow-pulse': 'glowPulse 2s ease-in-out infinite',
      },
      keyframes: {
        glowPulse: {
          '0%, 100%': { boxShadow: '0 0 5px rgba(79, 70, 229, 0.3), 0 0 10px rgba(79, 70, 229, 0.1)' },
          '50%': { boxShadow: '0 0 15px rgba(79, 70, 229, 0.6), 0 0 25px rgba(79, 70, 229, 0.3)' },
        }
      }
    },
  },
  plugins: [],
}
