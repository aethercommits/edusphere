/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      colors: {
        brand: {
          primary: 'var(--brand-primary, #1D4ED8)',
          secondary: 'var(--brand-secondary, #4B7A3F)',
        },
      },
    },
  },
  plugins: [],
};
