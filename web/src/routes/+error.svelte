<script lang="ts">
	import { page } from '$app/state';
</script>

<h1>{page.status === 404 ? 'Page introuvable' : 'Impossible de charger la page'}</h1>
<p class="soft" style="margin: 8px 0 20px">
	{page.status === 404 ? "Ce projet n'existe pas ou plus." : 'Vigil ne répond pas. Réessaie dans un instant.'}
</p>
<a class="link" href="/">Retour à l'accueil</a>
