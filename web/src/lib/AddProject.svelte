<script lang="ts">
	import { goto } from '$app/navigation';
	import { send, type Overview } from './api';
	import Modal from './Modal.svelte';

	let { repos, onclose }: { repos: Overview['loose_repos']; onclose: () => void } = $props();
	let name = $state('');
	let description = $state('');
	let technologies = $state('');
	let chosen = $state<number[]>([]);

	function pick(event: Event & { currentTarget: HTMLInputElement }, repo: Overview['loose_repos'][number]) {
		if (event.currentTarget.checked && !name.trim()) name = repo.name;
	}

	async function add() {
		const body = { name, description, technologies: technologies.split(','), repos: chosen };
		if (!technologies.trim()) body.technologies = [];
		const { id } = await send<{ id: number }>('/projects', body);
		await goto(`/projets/${id}`);
	}
</script>

<Modal title="Ajouter un projet" action="Ajouter" onsubmit={add} {onclose}>
	{#if repos.length}
		<fieldset>
			<legend>Dépôts sans projet</legend>
			{#each repos as repo (repo.id)}
				<label class="check"><input type="checkbox" value={repo.id} bind:group={chosen} onchange={(e) => pick(e, repo)} />{repo.name}</label>
			{/each}
		</fieldset>
	{/if}
	<label>Nom<input bind:value={name} required minlength="2" maxlength="100" autocomplete="off" /></label>
	<label>Description (facultatif)<input bind:value={description} maxlength="2000" autocomplete="off" /></label>
	<label>
		Technologies (facultatif)
		<input bind:value={technologies} placeholder="Django, Svelte" autocomplete="off" />
		<span class="soft small hint">La veille te signale ce qui les concerne. Vide : les langages des dépôts cochés.</span>
	</label>
</Modal>

<style>
	fieldset { margin: 0; padding: 0; border: 0; max-height: 220px; overflow-y: auto; }
	legend { padding: 0; font-weight: 600; }
	.check { display: flex; align-items: center; gap: 12px; min-height: 40px; overflow-wrap: anywhere; cursor: pointer; }
	.check input { flex: none; width: 20px; height: 20px; accent-color: var(--accent); }
	.hint { font-weight: 400; }
</style>
