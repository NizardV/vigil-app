<script lang="ts">
	import type { Snippet } from 'svelte';

	// Fenêtre avec un formulaire. `onsubmit` lève une erreur lisible en cas de refus : la saisie est gardée.
	type Props = { title: string; action: string; onsubmit: () => Promise<void>; onclose: () => void; children: Snippet };
	let { title, action, onsubmit, onclose, children }: Props = $props();
	let error = $state('');
	let busy = $state(false);

	const show = (dialog: HTMLDialogElement) => dialog.showModal();

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		if (busy) return;
		busy = true;
		error = '';
		try {
			await onsubmit();
		} catch (cause) {
			error = (cause as Error).message;
		}
		busy = false;
	}
</script>

<dialog {@attach show} aria-label={title} {onclose}>
	<form onsubmit={submit}>
		<h2>{title}</h2>
		{@render children()}
		<p class="bad" role="alert">{error}</p>
		<div class="actions">
			<button class="button main" type="submit" disabled={busy}>{busy ? 'Un instant…' : action}</button>
			<button class="button" type="button" onclick={onclose}>Annuler</button>
		</div>
	</form>
</dialog>

<style>
	dialog { width: min(520px, calc(100vw - 32px)); max-height: calc(100dvh - 32px); padding: 24px; color: var(--ink); background: var(--panel); border: 1px solid var(--line); border-radius: 12px; }
	dialog::backdrop { background: rgb(8 9 20 / 0.55); }
	form { display: grid; gap: 16px; }
	h2 { margin: 0; }
	[role='alert']:empty { display: none; }
	form > :global(label) { display: grid; gap: 6px; font-weight: 600; }
	form :global(input:not([type='checkbox'])), form :global(select) { width: 100%; min-height: 44px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--bg); font-weight: 400; }
</style>
