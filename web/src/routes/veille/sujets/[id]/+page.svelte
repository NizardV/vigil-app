<script lang="ts">
	import FollowStory from '#lib/FollowStory.svelte';
	import WatchItems from '#lib/WatchItems.svelte';
	import { ago, count } from '#lib/format.ts';

	let { data } = $props();
</script>

<svelte:head><title>{data.title} | Vigil</title></svelte:head>

<a class="link small" href="/veille">Retour à la veille</a>
<h1>{data.title}</h1>
<p class="soft small">{count(data.sources, 'source', 'sources')}, dernier article {ago(data.updated_at)}</p>
<p class="summary">{data.summary}</p>
{#if data.server}<p class={data.concerned ? 'bad' : 'good'}>{data.server}</p>{/if}
<div class="actions"><FollowStory story={data} /></div>

<h2>Ce qui en parle</h2>
<WatchItems items={data.items} />

<style>
	h1 { margin: 12px 0 6px; }
	.summary { margin: 16px 0 8px; font-size: 1.125rem; max-width: 65ch; }
	.actions { margin-top: 16px; }
</style>
