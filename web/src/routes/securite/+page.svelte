<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import Findings from '#lib/Findings.svelte';
	import { count } from '#lib/format.ts';

	let { data } = $props();

	// Les filtres vivent dans l'adresse : un lien de l'accueil arrive déjà filtré.
	let severity = $derived(Number(page.url.searchParams.get('gravite')) || 0);
	let project = $derived(page.url.searchParams.get('projet') ?? '');
	let names = $derived([...new Set(data.findings.flatMap((f) => (f.project ? [f.project] : [])))].sort());
	let shown = $derived(
		data.findings.filter(
			(f) =>
				f.severity >= severity &&
				(!project || (project === 'serveur' ? f.target.startsWith('Serveur ') : f.project === project))
		)
	);

	function filter(key: string, value: string) {
		const query = new URLSearchParams(page.url.search);
		if (value) query.set(key, value);
		else query.delete(key);
		goto(`/securite?${query}`, { replace: true, reset: false });
	}
</script>

<svelte:head><title>Sécurité | Vigil</title></svelte:head>

<h1>{count(shown.length, 'constat ouvert', 'constats ouverts')}</h1>
<div class="filters">
	<label>
		<span class="soft small">Gravité</span>
		<select value={String(severity || '')} onchange={(e) => filter('gravite', e.currentTarget.value)}>
			<option value="">Toutes</option>
			<option value="2">Moyenne et plus</option>
			<option value="3">Haute et critique</option>
		</select>
	</label>
	<label>
		<span class="soft small">Projet</span>
		<select value={project} onchange={(e) => filter('projet', e.currentTarget.value)}>
			<option value="">Tous</option>
			{#each names as name (name)}<option value={name}>{name}</option>{/each}
			<option value="serveur">Serveur</option>
		</select>
	</label>
</div>
<Findings findings={shown} showProject />

<style>
	.filters { display: flex; flex-wrap: wrap; gap: 12px; margin: 16px 0 20px; }
	label { display: grid; gap: 4px; }
	select { min-height: 44px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--panel); }
</style>
