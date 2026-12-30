<script lang="ts">
	import { send, type Story } from './api';

	let { story }: { story: Story } = $props();
	let changed = $state<boolean>();
	let error = $state('');
	let followed = $derived(changed ?? story.followed);

	async function toggle() {
		const next = !followed;
		changed = next;
		error = '';
		try {
			await send(`/watch/stories/${story.id}`, { followed: next });
		} catch (cause) {
			changed = !next;
			error = (cause as Error).message;
		}
	}
</script>

<button class="button" type="button" aria-pressed={followed} title="Prévenir sur Discord quand le sujet avance" onclick={toggle}>
	{followed ? 'Suivi' : 'Suivre'}
</button>
{#if error}<span class="bad small" role="alert">{error}</span>{/if}
