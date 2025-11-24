/** @type {import('tailwindcss').Config} */
module.exports = {
	darkMode: ['class'],
	content: [
		'./pages/**/*.{ts,tsx}',
		'./components/**/*.{ts,tsx}',
		'./app/**/*.{ts,tsx}',
		'./src/**/*.{ts,tsx}',
	],
	theme: {
		container: {
			center: true,
			padding: '2rem',
			screens: {
				'sm': '640px',
				'md': '768px',
				'lg': '1024px',
				'xl': '1280px',
				'2xl': '1536px',
			},
		},
		extend: {
			colors: {
				primary: {
					50: '#E6F0FF',
					100: '#CCE0FF',
					500: '#0066FF',
					600: '#0052CC',
					900: '#003D99',
					DEFAULT: '#0066FF',
				},
				neutral: {
					50: '#FAFAFA',
					100: '#F5F5F5',
					200: '#E5E5E5',
					500: '#A3A3A3',
					700: '#404040',
					900: '#171717',
				},
				success: {
					500: '#10B981',
					DEFAULT: '#10B981',
				},
				warning: {
					500: '#F59E0B',
					DEFAULT: '#F59E0B',
				},
				error: {
					500: '#EF4444',
					DEFAULT: '#EF4444',
				},
				info: {
					500: '#3B82F6',
					DEFAULT: '#3B82F6',
				},
				ai: {
					bg: '#F0F9FF',
					accent: '#6366F1',
				},
				background: {
					page: '#FAFAFA',
					surface: '#FFFFFF',
				},
			},
			spacing: {
				'xs': '8px',
				'sm': '16px',
				'md': '24px',
				'lg': '32px',
				'xl': '48px',
				'2xl': '64px',
				'3xl': '96px',
				'4xl': '128px',
			},
			borderRadius: {
				'sm': '8px',
				'md': '12px',
				'lg': '16px',
				'xl': '24px',
				'full': '9999px',
			},
			boxShadow: {
				'sm': '0 1px 3px rgba(0, 0, 0, 0.1), 0 1px 2px rgba(0, 0, 0, 0.06)',
				'md': '0 10px 15px rgba(0, 0, 0, 0.1), 0 4px 6px rgba(0, 0, 0, 0.05)',
				'lg': '0 20px 25px rgba(0, 0, 0, 0.1), 0 10px 10px rgba(0, 0, 0, 0.04)',
			},
			fontFamily: {
				sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
			},
			fontSize: {
				'hero': '64px',
				'title-l': '48px',
				'title-m': '32px',
				'title-s': '24px',
				'body-l': '18px',
				'body': '16px',
				'small': '14px',
				'caption': '12px',
			},
			lineHeight: {
				'tight': '1.1',
				'snug': '1.2',
				'normal': '1.3',
				'relaxed': '1.5',
				'loose': '1.6',
			},
			transitionDuration: {
				'fast': '200ms',
				'normal': '250ms',
				'slow': '300ms',
				'deliberate': '400ms',
			},
		},
	},
	plugins: [require('tailwindcss-animate')],
}