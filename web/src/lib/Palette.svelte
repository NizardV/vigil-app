<script lang="ts">
	import { goto } from '$app/navigation';
	import { get, type Overview } from './api';

	type Entry = { label: string; hint: string; href: string };

	const PAGES: Entry[] = [
		{ label: 'Accueil', hint: 'Page', href: '/' },
		{ label: 'Sécurité', hint: 'Page', href: '/securite' },
		{ label: 'Ajouter un projet', hint: 'Action', href: '/?ajouter=projet' },
		{ label: 'Surveiller un site', hint: 'Action', href: '/?ajouter=site' },
		{ label: 'Alertes ignorées', hint: 'Sécurité', href: '/securite?ignorees=1' },
		{ label: 'Veille', hint: 'Page', href: '/veille' },
		{ label: 'À lire plus tard', hint: 'Veille', href: '/veille?plus-tard=1' },
		{ label: 'Choisir mes thématiques', hint: 'Veille', href: '/veille/thematiques' },
		{ label: 'Projets', hint: 'Réglages', href: '/admin/core/project/' },
		{ label: 'Dépôts suivis', hint: 'Réglages', href: '/admin/projects/trackedrepo/' },
		{ label: 'Sites surveillés', hint: 'Réglages', href: '/admin/system/sitestatus/' },
		{ label: 'Tâches de fond', hint: 'Réglages', href: '/admin/procrastinate/procrastinatejob/' },
		{ label: 'Applications connectées', hint: 'Réglages', href: '/admin/allauth_idp_oidc/client/' },
		{ label: 'Passkeys', hint: 'Réglages', href: '/admin/2fa/passkeys/' }
	];

	let dialog: HTMLDialogElement;
	let query = $state('');
	let selected = $state(0);
	let entries = $state<Entry[]>(PAGES);

	const plain = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
	let found = $derived.by(() => {
		const words = plain(query).split(/\s+/).filter(Boolean);
		return entries.filter((e) => words.every((w) => plain(`${e.label} ${e.hint}`).includes(w))).slice(0, 9);
	});

	export async function open() {
		if (dialog.open) return;
		query = '';
		selected = 0;
		dialog.showModal();
		const { projects } = await get<Overview>('/overview', fetch);
		entries = [
			...projects.map((p) => ({ label: p.name, hint: 'Projet', href: `/projets/${p.id}` })),
			...projects.flatMap((p) => p.repos.map((r) => ({ label: r, hint: `Dépôt de ${p.name}`, href: `/projets/${p.id}` }))),
			...projects.flatMap((p) => p.sites.map((s) => ({ label: s.name, hint: `Site de ${p.name}`, href: s.url }))),
			...PAGES
		];
	}

	function choose(entry: Entry | undefined) {
		if (!entry) return;
		dialog.close();
		if (entry.href.startsWith('http')) window.open(entry.href, '_blank', 'noreferrer');
		else if (entry.href.startsWith('/admin')) location.href = entry.href;
		else goto(entry.href);
	}

	function onkeydown(event: KeyboardEvent) {
		if (event.key === 'ArrowDown') selected = Math.min(selected + 1, found.length - 1);
		else if (event.key === 'ArrowUp') selected = Math.max(selected - 1, 0);
		else if (event.key === 'Enter') choose(found[selected]);
		else return;
		event.preventDefault();
	}
</script>

<svelte:window
	onkeydown={(event) => {
		if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
			event.preventDefault();
			open();
		}
	}}
/>

<dialog bind:this={dialog} aria-label="Rechercher" onclick={(e) => e.target === dialog && dialog.close()}>
	<input
		type="text"
		role="combobox"
		aria-expanded="true"
		aria-controls="resultats"
		aria-activedescendant={found[selected] ? `resultat-${selected}` : undefined}
		aria-label="Projet, dépôt, site ou réglage"
		placeholder="Projet, dépôt, site ou réglage"
		autocomplete="off"
		bind:value={query}
		oninput={() => (selected = 0)}
		{onkeydown}
	/>
	<div id="resultats" role="listbox" aria-label="Résultats">
		{#each found as entry, i (entry.hint + entry.label)}
			<button
				type="button"
				tabindex="-1"
				id="resultat-{i}"
				role="option"
				aria-selected={i === selected}
				onpointermove={() => (selected = i)}
				onclick={() => choose(entry)}
			>
				<span>{entry.label}</span><span class="soft small">{entry.hint}</span>
			</button>
		{:else}
			<p class="empty">Aucun résultat.</p>
		{/each}
	</div>
</dialog>

<style>
	dialog { width: min(560px, calc(100vw - 32px)); margin: 12vh auto auto; padding: 0; color: var(--ink); background: var(--panel); border: 1px solid var(--line); border-radius: 12px; }
	dialog::backdrop { background: rgb(8 9 20 / 0.55); }
	input { width: 100%; padding: 16px; border: 0; border-bottom: 1px solid var(--line); background: none; outline: none; }
	#resultats { padding: 6px; }
	button { display: flex; justify-content: space-between; align-items: center; gap: 12px; width: 100%; min-height: 44px; padding: 8px 10px; border: 0; border-radius: 8px; background: none; text-align: left; cursor: pointer; }
	button[aria-selected='true'] { background: var(--hover); }
</style>
