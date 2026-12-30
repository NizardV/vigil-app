<script lang="ts">
	// L'image vient du site de l'article : sans référent, chargée à l'approche, et retirée si elle ne répond pas.
	let { src }: { src: string } = $props();
	let failed = $state(false);
</script>

{#if src && !failed}
	<img {src} alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror={() => (failed = true)} />
{/if}

<style>
	img { display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 8px; background: var(--hover); }
</style>
