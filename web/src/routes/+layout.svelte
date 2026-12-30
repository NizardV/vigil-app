<script lang="ts">
	import '../app.css';
	import { navigating, page } from '$app/state';
	import Palette from '#lib/Palette.svelte';

	let { children } = $props();
	let palette: Palette;
	const section = (path: string) => (page.url.pathname.startsWith(path) ? 'page' : undefined);
	const here = (path: string) => (page.url.pathname === path ? 'page' : undefined);
</script>

<header>
	<nav aria-label="Principal">
		<a class="brand" href="/"><img src="/static/vigil/favicon-32.png" alt="" width="24" height="24" />Vigil</a>
		<a href="/" aria-current={here('/')}>Accueil</a>
		<a href="/securite" aria-current={here('/securite')}>Sécurité</a>
		<a href="/veille" aria-current={section('/veille')}>Veille</a>
		<a href="/admin/" data-sveltekit-reload>Réglages</a>
		<button type="button" onclick={() => palette.open()}>Rechercher <kbd>Ctrl K</kbd></button>
	</nav>
</header>
<main aria-busy={!!navigating.to}>{@render children()}</main>
<Palette bind:this={palette} />

<style>
	header { background: var(--panel); border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 1; }
	nav { max-width: 1080px; margin: 0 auto; padding: 0 16px; display: flex; align-items: center; gap: 4px; overflow-x: auto; }
	nav a { flex: none; padding: 14px 10px; color: var(--soft); border-bottom: 2px solid transparent; }
	nav a:hover, nav a[aria-current] { color: var(--ink); }
	nav a[aria-current] { border-color: var(--accent); }
	nav .brand { display: flex; align-items: center; gap: 8px; margin-right: 12px; padding-left: 0; font-weight: 650; color: var(--ink); }
	button { flex: none; margin-left: auto; min-height: 36px; padding: 4px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--bg); color: var(--soft); cursor: pointer; }
	kbd { font: inherit; font-size: 0.8125rem; margin-left: 8px; }
	@media (max-width: 640px) {
		nav { flex-wrap: wrap; gap: 0; }
		nav .brand { padding-bottom: 6px; }
		nav a:not(.brand) { order: 1; padding-block: 8px 10px; }
		nav a:nth-child(2) { padding-left: 0; }
		button { min-height: 40px; }
		nav::after { content: ''; flex-basis: 100%; }
		kbd { display: none; }
	}
</style>
