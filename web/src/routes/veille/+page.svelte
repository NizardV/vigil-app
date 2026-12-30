<script lang="ts">
	import FollowStory from '#lib/FollowStory.svelte';
	import Picture from '#lib/Picture.svelte';
	import WatchItems from '#lib/WatchItems.svelte';
	import { ago, count } from '#lib/format.ts';

	let { data } = $props();
	let [lead, ...others] = $derived(data.watch.stories);
	let everything = $derived(!data.saved && !data.theme);
	const current = (active: boolean) => (active ? 'page' : undefined);
</script>

<svelte:head><title>Veille | Vigil</title></svelte:head>

<div class="heading">
	<h1>{data.saved ? 'À lire plus tard' : 'Quoi de neuf'}</h1>
	<a class="link" href="/veille/thematiques">Choisir mes thématiques</a>
</div>

<nav class="actions chips" aria-label="Filtrer la veille">
	<a class="button" href="/veille" aria-current={current(everything)}>Tout</a>
	<a class="button" href="/veille?plus-tard=1" aria-current={current(data.saved)}>À lire plus tard</a>
	{#each data.watch.themes as theme (theme.id)}
		<a class="button" href="/veille?thematique={theme.id}" aria-current={current(data.theme === theme.id)}>{theme.name}</a>
	{/each}
</nav>

{#if lead}
	<section class={['lead', 'panel', lead.image && 'pictured']}>
		<div class="text">
			<p class="soft small">Le sujet du moment, {count(lead.sources, 'source', 'sources')}, {ago(lead.updated_at)}</p>
			<h2><a href="/veille/sujets/{lead.id}">{lead.title}</a></h2>
			<p>{lead.summary}</p>
			{#if lead.server}<p class={lead.concerned ? 'bad' : 'good'}>{lead.server}</p>{/if}
			<div class="actions">
				<a class="button main" href="/veille/sujets/{lead.id}">Lire le sujet</a>
				<FollowStory story={lead} />
			</div>
		</div>
		{#if lead.image}<div class="picture"><Picture src={lead.image} /></div>{/if}
	</section>
{/if}

{#if others.length}
	<div class="others">
		{#each others as story (story.id)}
			<a class="other" href="/veille/sujets/{story.id}">
				<span class="soft small">{count(story.sources, 'source', 'sources')}, {ago(story.updated_at)}</span>
				<strong>{story.title}</strong>
				{#if story.server}<span class={['small', story.concerned ? 'bad' : 'good']}>{story.server}</span>{/if}
			</a>
		{/each}
	</div>
{/if}

{#if !data.saved && lead}<h2>Pour toi</h2>{/if}
{#if data.watch.items.length}
	<WatchItems items={data.watch.items} />
{:else if data.saved}
	<p class="soft">Rien de côté pour le moment. Utilise « À lire plus tard » sur un article ou une vidéo.</p>
{:else if !data.watch.themes.length}
	<p class="soft">Tu ne suis aucune thématique. <a class="link" href="/veille/thematiques">En choisir</a></p>
{:else if !lead}
	<p class="soft">Rien de nouveau ici. Après avoir coché une thématique, compte une demi-heure pour les premiers articles.</p>
{/if}

<style>
	.chips { margin: 16px 0 24px; }
	.lead { padding: 24px; }
	.lead h2 { margin: 6px 0 10px; font-size: 1.5rem; line-height: 1.25; }
	.lead h2 a:hover { text-decoration: underline; }
	.lead .text > p + p { margin-top: 10px; }
	.lead .actions { margin-top: 18px; }
	.lead.pictured { display: grid; grid-template-columns: 1.4fr 1fr; gap: 28px; align-items: center; }
	.panel > * + * { border-top: 0; }
	.others { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 0 28px; margin-top: 8px; }
	.other { display: grid; gap: 4px; align-content: start; padding: 16px 0; border-bottom: 1px solid var(--line); }
	.other strong { font-weight: 600; line-height: 1.35; }
	.other:hover strong { text-decoration: underline; }
	@media (max-width: 720px) {
		.lead { padding: 18px 16px; }
		.lead h2 { font-size: 1.25rem; }
		.lead.pictured { grid-template-columns: 1fr; gap: 16px; }
		.lead .picture { order: -1; }
		.chips { flex-wrap: nowrap; overflow-x: auto; margin-inline: -16px; padding: 2px 16px; }
		.chips .button { flex: none; }
	}
</style>
