/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // The four palette colours
        canvas: '#F8FAFC',
        sky: '#D9EAFD',
        line: '#BCCCDC',
        steel: '#9AA6B2',
        // Derived from them: a softer fill, and darker shades that are readable on white
        mist: '#E9F2FD',
        sheet: '#FFFFFF',
        ink: '#1B2A3A',
        muted: '#566472',
        brand: { DEFAULT: '#3A6EA5', dark: '#2F5D8C', soft: '#D9EAFD' },
        // Verdict colours
        go: { DEFAULT: '#0A7450', soft: '#E3F5EC' },
        pivot: { DEFAULT: '#855400', bright: '#F2A900', soft: '#FDF3D9' },
        nogo: { DEFAULT: '#B51E37', soft: '#FCE8EB' },
      },
      fontFamily: {
        display: ['"Bricolage Grotesque"', 'system-ui', 'sans-serif'],
        sans: ['"Instrument Sans"', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
