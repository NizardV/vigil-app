<script lang="ts">
	import type { Finding } from './api';
	import { ago } from './format';

	let { findings, showProject = false }: { findings: Finding[]; showProject?: boolean } = $props();
</script>

<div class="panel">
	{#each findings as finding (finding.id)}
		<svelte:element
			this={finding.url ? 'a' : 'div'}
			class="row"
			href={finding.url || undefined}
			target={finding.url ? '_blank' : undefined}
			rel={finding.url ? 'noreferrer' : undefined}
		>
			<span class={['pill', finding.severity >= 3 && 'bad']}>{finding.severity_label}</span>
			<span class="grow">
				{finding.title}
				<span class="soft small where">
					{showProject && finding.project && finding.project.toLowerCase() !== finding.target.toLowerCase() ? `${finding.project}, ` : ''}{finding.target},
					vu {ago(finding.first_seen)}
				</span>
			</span>
		</svelte:element>
	{:else}
		<p class="empty">Aucun constat ouvert.</p>
	{/each}
</div>

<style>
	.where { display: block; }
	.pill { flex: none; min-width: 5.2em; text-align: center; }
	.grow { overflow-wrap: anywhere; }
</style>
