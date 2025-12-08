/** @type {import('tailwindcss').Config} */
export default {
    content: [
        "./index.html",
        "./src/**/*.{js,ts,jsx,tsx}",
    ],
    theme: {
        extend: {
            colors: {
                'glass-surface': 'rgba(255, 255, 255, 0.4)',
                'glass-border': 'rgba(255, 255, 255, 0.2)',
                'text-primary': '#1a1a1a',
                'text-secondary': '#666666',
            },
            fontFamily: {
                sans: ['Inter', 'sans-serif'],
            },
            backdropBlur: {
                xs: '2px',
            }
        },
    },
    plugins: [],
}
