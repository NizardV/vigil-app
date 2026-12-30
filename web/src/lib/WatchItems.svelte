<script lang="ts">
	import { send, type WatchItem } from './api';
	import { ago } from './format';
	import Picture from './Picture.svelte';

	let { items, onsaved }: { items: WatchItem[]; onsaved?: (item: WatchItem, saved: boolean) => void } = $props();

	// État local par article : le clic se voit tout de suite, et il est annulé si Vigil refuse.
	type Change = { liked?: boolean; saved?: boolean; hidden?: boolean };
	let changes = $state<Record<number, Change>>({});
	let error = $state('');
	let rows = $derived(
		items.map((item) => ({ item, state: { liked: item.liked, saved: item.saved, hidden: false, ...changes[item.id] } }))
	);

	async function change(item: WatchItem, next: Change, body: object) {
		const before = changes[item.id];
		changes[item.id] = { ...before, ...next };
		error = '';
		try {
			await send(`/watch/articles/${item.id}`, body);
			if (next.saved !== undefined) onsaved?.(item, next.saved);
		} catch (cause) {
			changes[item.id] = before ?? {};
			error = (cause as Error).message;
		}
	}

	function opened(item: WatchItem) {
		send(`/watch/articles/${item.id}`, { opened: true }).catch(() => {}); // sans effet visible : rien à signaler
	}
</script>

<p class="bad small" role="alert">{error}</p>
<ul>
	{#each rows as { item, state } (item.id)}
		<li>
			{#if state.hidden}
				<p class="soft">
					Vigil en proposera moins de ce genre.
					<button class="button" type="button" onclick={() => change(item, { hidden: false }, { rating: null })}>Annuler</button>
				</p>
			{:else}
				<article class={{ pictured: item.image }}>
					{#if item.image}<div class="picture"><Picture src={item.image} /></div>{/if}
					<div>
						<h3><a href={item.url} target="_blank" rel="noreferrer" onclick={() => opened(item)}>{item.title}</a></h3>
						<p class="soft small">{item.is_video ? 'Vidéo, ' : ''}{item.source}, {ago(item.published_at)}</p>
						{#if item.summary}<p class="summary">{item.summary}</p>{/if}
						{#if item.reason}<p class={['small', item.kind === 'theme' ? 'soft' : 'why']}>{item.reason}</p>{/if}
						<div class="actions">
							<button class="button" type="button" aria-pressed={state.liked} onclick={() => change(item, { liked: !state.liked }, { rating: state.liked ? null : 1 })}>Plus comme ça</button>
							<button class="button" type="button" onclick={() => change(item, { hidden: true, liked: false }, { rating: -1 })}>Moins comme ça</button>
							<button class="button" type="button" aria-pressed={state.saved} onclick={() => change(item, { saved: !state.saved }, { saved: !state.saved })}>À lire plus tard</button>
						</div>
					</div>
				</article>
			{/if}
		</li>
	{/each}
</ul>

<style>
	ul { list-style: none; margin: 0; padding: 0; }
	li { padding: 20px 0; border-top: 1px solid var(--line); }
	li:first-child { border-top: 0; padding-top: 0; }
	.pictured { display: grid; grid-template-columns: 200px 1fr; gap: 20px; }
	h3 { margin: 0; font-size: 1.0625rem; line-height: 1.35; overflow-wrap: anywhere; }
	h3 a:hover { text-decoration: underline; }
	.summary { margin: 6px 0; max-width: 68ch; }
	.why { color: var(--accent); }
	.actions { margin-top: 10px; }
	p button { margin-left: 8px; }
	[role='alert']:empty { display: none; }
	@media (max-width: 640px) {
		.pictured { grid-template-columns: 1fr; gap: 12px; }
	}
</style>
