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
					600: '#059669',
					DEFAULT: '#10B981',
				},
				warning: {
					500: '#F59E0B',
					600: '#D97706',
					DEFAULT: '#F59E0B',
				},
				error: {
					500: '#EF4444',
					600: '#DC2626',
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
				// Premium Dark Theme Colors - Apple/Google Inspired
				dark: {
					base: '#09090B',      // Deep black with slight warmth
					surface: '#0F0F12',   // Elevated surface
					elevated: '#18181B',  // Cards and containers
					hover: '#1F1F23',     // Hover states
					'border-subtle': '#27272A',
					'border-default': '#3F3F46',
					'border-accent': '#52525B',
				},
				// Accent colors for magical dark theme
				accent: {
					blue: '#3B82F6',
					purple: '#8B5CF6',
					cyan: '#06B6D4',
					glow: 'rgba(59, 130, 246, 0.15)',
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
				// Premium dark shadows
				'dark-sm': '0 1px 2px rgba(0, 0, 0, 0.4)',
				'dark-md': '0 4px 16px rgba(0, 0, 0, 0.5)',
				'dark-lg': '0 8px 32px rgba(0, 0, 0, 0.6)',
				'dark-xl': '0 16px 48px rgba(0, 0, 0, 0.7)',
				// Glow effects for magical feel
				'glow-blue': '0 0 20px rgba(59, 130, 246, 0.3)',
				'glow-purple': '0 0 20px rgba(139, 92, 246, 0.3)',
				'glow-subtle': '0 0 40px rgba(59, 130, 246, 0.1)',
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