<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import AddProject from '#lib/AddProject.svelte';
	import AddSite from '#lib/AddSite.svelte';
	import type { Site } from '#lib/api.ts';
	import { ago, count } from '#lib/format.ts';

	let { data } = $props();

	// La fenêtre ouverte vit dans l'adresse : la recherche (Ctrl+K) peut y mener.
	let adding = $derived(page.url.searchParams.get('ajouter'));
	const close = () => page.url.search && goto('/', { replace: true, reset: false });

	function sites(list: Site[]): { text: string; tone: string } {
		const down = list.filter((s) => !s.is_up).length;
		if (!list.length) return { text: 'Aucun site', tone: 'soft' };
		if (down) return { text: list.length === 1 ? 'En panne' : `${down} sur ${list.length} en panne`, tone: 'bad state' };
		return { text: 'En ligne', tone: 'good state' };
	}

	let rows = $derived(data.projects.map((project) => ({ ...project, site: sites(project.sites) })));
</script>

<svelte:head><title>Vigil</title></svelte:head>

<h1>
	{data.todo.length ? count(data.todo.length, 'point à traiter', 'points à traiter') : 'Tout va bien'}
</h1>
<p class="soft small" style="margin: 4px 0 20px">Dépôts synchronisés {ago(data.synced_at)}</p>

{#if data.todo.length}
	<div class="panel">
		{#each data.todo as item (item.kind + item.title)}
			<a class="row" href={item.href} data-sveltekit-reload={item.href.startsWith('/admin') || undefined}>
				<span class="grow">
					<span class="state {item.urgent ? 'bad' : 'warn'}"><span class="ink">{item.title}</span></span>
					{#if item.detail}<span class="soft small detail">{item.detail}</span>{/if}
				</span>
				<span class="link">Voir</span>
			</a>
		{/each}
	</div>
{/if}

<div class="heading">
	<h2>Projets</h2>
	<div class="actions">
		<a class="button" href="/?ajouter=projet" data-sveltekit-reset="off">Ajouter un projet</a>
		<a class="button" href="/?ajouter=site" data-sveltekit-reset="off">Surveiller un site</a>
	</div>
</div>
<div class="panel projects">
	<div class="head soft small" aria-hidden="true">
		<span>Projet</span><span>Site</span><span>PR ouvertes</span><span>Sécurité</span><span>Dernier push</span>
	</div>
	{#each rows as project (project.id)}
		<a class="line" href="/projets/{project.id}">
			<span class="name">
				<strong>{project.name}</strong>
				<span class="soft small">{count(project.repos.length, 'dépôt', 'dépôts')}{project.sso ? ', connexion Vigil' : ''}</span>
			</span>
			<span class={project.site.tone}>{project.site.text}</span>
			<span class={['num', !project.open_prs && 'soft']}>{project.open_prs}<span class="unit">&nbsp;PR</span></span>
			<span class={['num', !project.findings && 'soft']}>
				{project.findings}<span class="unit">&nbsp;{project.findings === 1 ? 'constat' : 'constats'}</span>
				{#if project.findings_high}<span class="pill bad">{count(project.findings_high, 'grave', 'graves')}</span>{/if}
			</span>
			<span class="soft"><span class="unit">Push&nbsp;</span>{ago(project.last_push)}</span>
		</a>
	{:else}
		<p class="empty">Aucun projet pour le moment.</p>
	{/each}
</div>

{#if data.server_findings}
	<p class="small" style="margin-top: 16px">
		<a class="link" href="/securite?projet=serveur">{count(data.server_findings, 'constat', 'constats')} sur le serveur</a>
	</p>
{/if}

{#if adding === 'projet'}<AddProject repos={data.loose_repos} onclose={close} />{/if}
{#if adding === 'site'}<AddSite projects={data.projects} onclose={close} />{/if}

<style>
	.ink { color: var(--ink); }
	.detail { display: block; padding-left: 17px; }
	.head, .line { display: grid; grid-template-columns: 2.2fr 1.3fr 1fr 1.4fr 1.2fr; gap: 12px; align-items: center; padding: 12px 16px; }
	.head { padding-block: 8px; }
	.line:hover { background: var(--hover); }
	.name span { display: block; }
	.unit { display: none; }
	@media (max-width: 720px) {
		.head { display: none; }
		.projects > .line { border-top: 1px solid var(--line); }
		.projects > .head + .line { border-top: 0; }
		.line { grid-template-columns: 1fr auto; gap: 4px 12px; }
		.line > :nth-child(even) { justify-self: end; }
		.line > :nth-child(5) { grid-column: 1 / -1; font-size: 0.875rem; }
		.unit { display: inline; }
	}
</style>
