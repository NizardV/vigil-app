import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

// Application statique (ADR 0004) : Django sert app.html après connexion. En dev, l'API vient du Django local.
export default defineConfig({
	plugins: [sveltekit({ adapter: adapter({ fallback: 'app.html' }) })],
	server: { proxy: { '/api': 'http://localhost:8000', '/admin': 'http://localhost:8000' } }
});
