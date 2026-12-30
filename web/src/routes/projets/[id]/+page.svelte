<script lang="ts">
	import { refreshAll } from '$app/navigation';
	import AddSite from '#lib/AddSite.svelte';
	import { send, type Site } from '#lib/api.ts';
	import Findings from '#lib/Findings.svelte';
	import { ago, count } from '#lib/format.ts';

	let { data } = $props();
	let pulls = $derived(data.repos.flatMap((repo) => repo.pulls.map((pull) => ({ ...pull, repo: repo.name }))));
	let adding = $state(false);
	let error = $state('');

	async function stop(site: Site) {
		if (!confirm(`Ne plus surveiller « ${site.name} » ? Tu ne seras plus prévenu s'il tombe.`)) return;
		error = '';
		try {
			await send(`/sites/${site.id}`, {}, 'DELETE');
		} catch (cause) {
			error = (cause as Error).message;
		}
		await refreshAll();
	}
	const VERDICTS: Record<string, string> = { a_relancer: 'Inactif', a_archiver: 'Archivé', introuvable: 'Introuvable' };
</script>

<svelte:head><title>{data.name} | Vigil</title></svelte:head>

<div class="title">
	<h1>{data.name}</h1>
	<a class="link small" href="/admin/core/project/{data.id}/change/" data-sveltekit-reload>Modifier</a>
</div>
{#if data.description}<p class="soft">{data.description}</p>{/if}
{#if data.sso}<p class="soft">La connexion passe par Vigil.</p>{/if}

<div class="heading">
	<h2>Sites</h2>
	<button class="button" type="button" onclick={() => (adding = true)}>Surveiller un site</button>
</div>
<p class="bad" role="alert">{error}</p>
{#if data.sites.length}
	<div class="panel">
		{#each data.sites as site (site.id)}
			<div class="row site">
				<a class="grow" href={site.url} target="_blank" rel="noreferrer">{site.name}<span class="soft small block">{site.url}</span></a>
				<span class="right">
					<span class="state {site.is_up ? 'good' : 'bad'}">{site.is_up ? 'En ligne' : 'En panne'}</span>
					<span class="soft small block">depuis {ago(site.since).replace('il y a ', '')}</span>
				</span>
				<button class="button" type="button" aria-label="Ne plus surveiller {site.name}" onclick={() => stop(site)}>Arrêter</button>
			</div>
		{/each}
	</div>
{:else}
	<p class="soft">Aucun site surveillé.</p>
{/if}
{#if adding}<AddSite projectId={data.id} onclose={() => (adding = false)} />{/if}

<h2>Dépôts</h2>
<div class="panel">
	{#each data.repos as repo (repo.name)}
		<a class="row" href={repo.url} target="_blank" rel="noreferrer">
			<span class="grow">
				{repo.name}
				<span class="soft small block">{[repo.language, repo.is_private ? 'privé' : 'public'].filter(Boolean).join(', ')}</span>
			</span>
			{#if VERDICTS[repo.verdict]}<span class="pill">{VERDICTS[repo.verdict]}</span>{/if}
			<span class="soft small">Push {ago(repo.pushed_at)}</span>
		</a>
	{:else}
		<p class="empty">Aucun dépôt rattaché.</p>
	{/each}
</div>

<h2>{count(pulls.length, 'PR ouverte', 'PR ouvertes')}</h2>
{#if pulls.length}
	<div class="panel">
		{#each pulls as pull (pull.url)}
			<a class="row" href={pull.url} target="_blank" rel="noreferrer">
				<span class="grow">
					{pull.title}
					<span class="soft small block">{pull.repo} n° {pull.number}, {pull.author || 'auteur inconnu'}</span>
				</span>
				{#if pull.is_draft}<span class="pill">Brouillon</span>{/if}
				<span class="soft small right">{ago(pull.opened_at)}</span>
			</a>
		{/each}
	</div>
{/if}

<h2>{count(data.findings.length, 'constat de sécurité', 'constats de sécurité')}</h2>
{#if data.findings.length}<Findings findings={data.findings} />{/if}

<style>
	.title { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 4px; }
	.block { display: block; }
	.site a:hover { text-decoration: underline; }
	[role='alert']:empty { display: none; }
	.right { flex: none; text-align: right; }
	.grow { overflow-wrap: anywhere; }
</style>
