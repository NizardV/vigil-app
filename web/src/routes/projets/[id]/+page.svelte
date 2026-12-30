<script lang="ts">
	import Findings from '#lib/Findings.svelte';
	import { ago, count } from '#lib/format.ts';

	let { data } = $props();
	let pulls = $derived(data.repos.flatMap((repo) => repo.pulls.map((pull) => ({ ...pull, repo: repo.name }))));
	const VERDICTS: Record<string, string> = { a_relancer: 'Inactif', a_archiver: 'Archivé', introuvable: 'Introuvable' };
</script>

<svelte:head><title>{data.name} | Vigil</title></svelte:head>

<div class="title">
	<h1>{data.name}</h1>
	<a class="link small" href="/admin/core/project/{data.id}/change/" data-sveltekit-reload>Modifier</a>
</div>
{#if data.description}<p class="soft">{data.description}</p>{/if}
{#if data.sso}<p class="soft">La connexion passe par Vigil.</p>{/if}

{#if data.sites.length}
	<h2>Sites</h2>
	<div class="panel">
		{#each data.sites as site (site.name)}
			<a class="row" href={site.url} target="_blank" rel="noreferrer">
				<span class="grow">{site.name}<span class="soft small block">{site.url}</span></span>
				<span class="right">
					<span class="state {site.is_up ? 'good' : 'bad'}">{site.is_up ? 'En ligne' : 'En panne'}</span>
					<span class="soft small block">depuis {ago(site.since).replace('il y a ', '')}</span>
				</span>
			</a>
		{/each}
	</div>
{/if}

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
	.right { flex: none; text-align: right; }
	.grow { overflow-wrap: anywhere; }
</style>
