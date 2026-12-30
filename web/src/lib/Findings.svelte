<script lang="ts">
	import { refreshAll } from '$app/navigation';
	import { send, type Finding } from './api';
	import { ago } from './format';

	type Props = { findings: Finding[]; showProject?: boolean; ignored?: boolean };
	let { findings, showProject = false, ignored = false }: Props = $props();

	let asking = $state<number>(); // alerte dont on demande la raison
	let note = $state('');
	let busy = $state(false);
	let error = $state('');
	let last = $state<Finding>(); // dernière alerte ignorée : on peut l'annuler sur place

	const focus = (input: HTMLInputElement) => input.focus();

	async function change(finding: Finding, ignore: boolean) {
		if (busy) return;
		busy = true;
		error = '';
		try {
			await send(`/findings/${finding.id}`, { ignored: ignore, note: ignore ? note : '' });
			last = ignore ? finding : undefined;
			asking = undefined;
		} catch (cause) {
			error = (cause as Error).message;
		}
		await refreshAll();
		busy = false;
	}

	function ask(finding: Finding) {
		asking = finding.id;
		note = finding.note;
		error = '';
	}

	function submit(event: SubmitEvent, finding: Finding) {
		event.preventDefault();
		change(finding, true);
	}
</script>

<div aria-live="polite">
	{#if error}<p class="bad notice">{error}</p>{/if}
	{#if last}
		<p class="notice">
			<span>« {last.title} » est ignorée.</span>
			<button class="button" type="button" onclick={() => last && change(last, false)}>Annuler</button>
		</p>
	{/if}
</div>
<div class="panel">
	{#each findings as finding (finding.id)}
		<div class="row">
			<span class={['pill', finding.severity >= 3 && 'bad']}>{finding.severity_label}</span>
			<div class="grow">
				{#if finding.url}
					<a class="title" href={finding.url} target="_blank" rel="noreferrer">{finding.title}</a>
				{:else}
					{finding.title}
				{/if}
				<span class="soft small where">
					{showProject && finding.project && finding.project.toLowerCase() !== finding.target.toLowerCase() ? `${finding.project}, ` : ''}{finding.target},
					vu {ago(finding.first_seen)}
				</span>
				{#if ignored && finding.note}<span class="small where">Raison : {finding.note}</span>{/if}
				{#if asking === finding.id}
					<form onsubmit={(event) => submit(event, finding)}>
						<input aria-label="Raison (facultatif)" placeholder="Raison (facultatif)" bind:value={note} maxlength="500" autocomplete="off" {@attach focus} />
						<button class="button main" type="submit">Ignorer</button>
						<button class="button" type="button" onclick={() => (asking = undefined)}>Annuler</button>
					</form>
				{/if}
			</div>
			{#if ignored}
				<button class="button" type="button" aria-label="Remettre : {finding.title}" onclick={() => change(finding, false)}>Remettre</button>
			{:else if asking !== finding.id}
				<button class="button" type="button" aria-label="Ignorer : {finding.title}" onclick={() => ask(finding)}>Ignorer</button>
			{/if}
		</div>
	{:else}
		<p class="empty">{ignored ? 'Aucune alerte ignorée.' : 'Aucun constat ouvert.'}</p>
	{/each}
</div>

<style>
	.where { display: block; }
	.pill { flex: none; min-width: 5.2em; text-align: center; }
	.grow { overflow-wrap: anywhere; }
	.title:hover { text-decoration: underline; }
	.row > .button { flex: none; }
	.notice { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin-bottom: 12px; }
	form { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
	input { flex: 1 1 220px; min-height: 40px; padding: 6px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--bg); }
	@media (max-width: 640px) {
		.row { flex-wrap: wrap; }
		.row > .grow { order: 1; flex-basis: 100%; }
		.row > .button { margin-left: auto; }
	}
</style>
