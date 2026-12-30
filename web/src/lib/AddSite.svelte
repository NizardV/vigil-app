<script lang="ts">
	import { refreshAll } from '$app/navigation';
	import { send } from './api';
	import Modal from './Modal.svelte';

	// `projects` : choix proposé ; `projectId` : projet déjà connu (page projet).
	type Props = { projects?: { id: number; name: string }[]; projectId?: number; onclose: () => void };
	let { projects = [], projectId, onclose }: Props = $props();
	let url = $state('');
	let name = $state('');
	let chosen = $state('');

	async function add() {
		await send('/sites', { url, name, project_id: projectId ?? (Number(chosen) || null) });
		await refreshAll();
		onclose();
	}
</script>

<Modal title="Surveiller un site" action="Vérifier et ajouter" onsubmit={add} {onclose}>
	<p class="soft">Vigil te prévient sur Discord si le site tombe, puis quand il revient.</p>
	<label>Adresse<input bind:value={url} required maxlength="300" placeholder="monsite.fr" inputmode="url" autocapitalize="none" autocomplete="off" /></label>
	<label>Nom (facultatif)<input bind:value={name} maxlength="100" autocomplete="off" /></label>
	{#if projects.length}
		<label>
			Projet
			<select bind:value={chosen}>
				<option value="">Aucun</option>
				{#each projects as project (project.id)}<option value={String(project.id)}>{project.name}</option>{/each}
			</select>
		</label>
	{/if}
</Modal>
