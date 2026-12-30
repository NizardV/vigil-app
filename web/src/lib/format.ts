const relative = new Intl.RelativeTimeFormat('fr', { numeric: 'auto' });
// Unité, durée en secondes, et seuil à partir duquel on l'emploie (« il y a 48 jours » plutôt que « le mois dernier »).
const UNITS: [Intl.RelativeTimeFormatUnit, number, number][] = [
	['year', 31536000, 2 * 31536000],
	['month', 2592000, 60 * 86400],
	['day', 86400, 86400],
	['hour', 3600, 3600],
	['minute', 60, 60]
];

/** « il y a 3 jours » */
export function ago(date: string | null | undefined): string {
	if (!date) return 'jamais';
	const seconds = (new Date(date).getTime() - Date.now()) / 1000;
	for (const [unit, size, from] of UNITS) {
		if (Math.abs(seconds) >= from) return relative.format(Math.trunc(seconds / size), unit);
	}
	return "à l'instant";
}

export const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
