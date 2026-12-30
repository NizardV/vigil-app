<script lang="ts">
	import { refreshAll } from '$app/navigation';
	import { send, type Theme } from '#lib/api.ts';
	import { count } from '#lib/format.ts';

	let { data } = $props();
	let name = $state('');
	let error = $state('');
	let done = $state('');
	let busy = $state('');
	let urls = $state<Record<number, string>>({});

	const MINE = 'Mes ajouts';
	let groups = $derived.by(() => {
		const names = [...new Set(data.themes.map((t) => t.category))];
		names.sort((a, b) => Number(b === MINE) - Number(a === MINE) || a.localeCompare(b, 'fr'));
		return names.map((category) => ({ category, themes: data.themes.filter((t) => t.category === category) }));
	});
	let followed = $derived(data.themes.filter((t) => t.followed).length);

	/** Lance une modification, puis relit la page : l'écran montre toujours ce que Vigil a vraiment enregistré. */
	async function run(key: string, action: () => Promise<unknown>, message: string) {
		if (busy) return;
		busy = key;
		error = done = '';
		try {
			await action();
			done = message;
		} catch (cause) {
			error = (cause as Error).message;
		}
		await refreshAll();
		busy = '';
	}

	function add(event: SubmitEvent) {
		event.preventDefault();
		const wanted = name.trim();
		if (wanted.length < 2) {
			error = 'Écris au moins deux lettres.';
			return;
		}
		run('add', async () => { await send('/watch/themes', { name: wanted }); name = ''; }, `« ${wanted} » est ajoutée. Les premiers articles arrivent d'ici une demi-heure.`);
	}

	function addSource(event: SubmitEvent, theme: Theme) {
		event.preventDefault();
		const url = (urls[theme.id] ?? '').trim();
		if (!url) {
			error = "Colle l'adresse d'un site ou d'une chaîne YouTube.";
			return;
		}
		run(`source-${theme.id}`, async () => { await send(`/watch/themes/${theme.id}/sources`, { url }); urls[theme.id] = ''; }, `Source ajoutée à « ${theme.name} ».`);
	}

	const toggle = (theme: Theme) =>
		run(`theme-${theme.id}`, () => send(`/watch/themes/${theme.id}`, { followed: !theme.followed }), theme.followed ? `« ${theme.name} » n'est plus suivie.` : `« ${theme.name} » est suivie. Les premiers articles arrivent d'ici une demi-heure.`);

	function remove(theme: Theme) {
		if (confirm(`Supprimer « ${theme.name} » et ses articles ? Pour une simple pause, décoche-la.`))
			run(`theme-${theme.id}`, () => send(`/watch/themes/${theme.id}`, {}, 'DELETE'), `« ${theme.name} » est supprimée.`);
	}

	function removeSource(theme: Theme, source: Theme['sources'][number]) {
		if (confirm(`Retirer « ${source.name} » de « ${theme.name} » ? Ses articles seront supprimés.`))
			run(`source-${theme.id}`, () => send(`/watch/sources/${source.id}`, {}, 'DELETE'), `« ${source.name} » est retirée.`);
	}
</script>

<svelte:head><title>Mes thématiques | Vigil</title></svelte:head>

<a class="link small" href="/veille">Retour à la veille</a>
<h1>Mes thématiques</h1>
<p class="soft">{count(followed, 'thématique suivie', 'thématiques suivies')}. Coche et décoche quand tu veux.</p>

<form class="add" onsubmit={add}>
	<label for="name">Suivre n'importe quel autre sujet</label>
	<div class="field">
		<input id="name" bind:value={name} maxlength="60" placeholder="Escalade, café, Japon…" autocomplete="off" oninput={() => (error = '')} />
		<button class="button main" type="submit">{busy === 'add' ? 'Ajout…' : 'Ajouter'}</button>
	</div>
</form>
<p class={['message', error ? 'bad' : 'good']} aria-live="polite">{error || done}</p>

{#each groups as group (group.category)}
	<h2>{group.category}</h2>
	<div class="panel">
		{#each group.themes as theme (theme.id)}
			<div class="theme">
				<label class="check">
					<input type="checkbox" checked={theme.followed} onchange={() => toggle(theme)} />
					<span>{theme.name}</span>
				</label>
				<details>
					<summary class="soft small">
						{count(theme.sources.length, 'source', 'sources')}{theme.sources.some((s) => s.failing) ? ', dont une en panne' : ''}
					</summary>
					<ul>
						{#each theme.sources as source (source.id)}
							<li>
								<span>{source.name} <span class={['small', source.failing ? 'bad' : 'soft']}>{source.failing ? 'ne répond plus' : source.kind}</span></span>
								<button class="button" type="button" aria-label="Retirer {source.name}" onclick={() => removeSource(theme, source)}>Retirer</button>
							</li>
						{/each}
					</ul>
					<form class="field" onsubmit={(event) => addSource(event, theme)}>
						<input aria-label="Adresse d'un site ou d'une chaîne YouTube pour {theme.name}" bind:value={urls[theme.id]} placeholder="Adresse d'un site ou d'une chaîne YouTube" autocomplete="off" />
						<button class="button" type="submit">{busy === `source-${theme.id}` ? 'Vérification…' : 'Ajouter'}</button>
					</form>
					{#if theme.custom}<button class="button bad" type="button" onclick={() => remove(theme)}>Supprimer la thématique</button>{/if}
				</details>
			</div>
		{/each}
	</div>
{/each}

<style>
	h1 { margin: 12px 0 6px; }
	.add { margin-top: 24px; max-width: 560px; }
	.add > label { font-weight: 600; }
	.field { display: flex; gap: 8px; margin-top: 8px; }
	.field input { flex: 1; min-height: 44px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--panel); }
	.message { min-height: 1.5em; margin-top: 8px; }
	.theme { display: grid; grid-template-columns: minmax(200px, 1fr) 2fr; gap: 4px 16px; padding: 6px 16px; }
	.check { display: flex; align-items: center; gap: 12px; min-height: 44px; cursor: pointer; align-self: start; }
	.check input { flex: none; width: 20px; height: 20px; accent-color: var(--accent); }
	summary { min-height: 44px; display: flex; align-items: center; cursor: pointer; }
	summary::before { content: '›'; margin-right: 8px; }
	details[open] summary::before { transform: rotate(90deg); }
	details[open] { padding-bottom: 14px; }
	ul { list-style: none; margin: 0; padding: 0; }
	li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 6px 0; overflow-wrap: anywhere; }
	details > .button { margin-top: 12px; }
	@media (max-width: 640px) { .theme { grid-template-columns: 1fr auto; } .theme details[open] { grid-column: 1 / -1; } }
</style>
