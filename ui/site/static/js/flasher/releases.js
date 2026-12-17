// SPDX-License-Identifier: MIT

import { languages, validLanguageImage } from "./languages.js?v=033f32d810";

const SYNCED_RELEASE_ROOT = "https://raw.githubusercontent.com/donttellmeimcute/dm32-web-cps-flasher/main/";

function catalogRoots(root) {
	const local = ["localhost", "127.0.0.1", "[::1]"].includes(globalThis.location?.hostname);
	return local ? [root] : [root, SYNCED_RELEASE_ROOT];
}

async function readCatalog(root, name, fresh) {
	const query = fresh ? `?check=${Date.now()}` : "";
	const res = await fetch(`${root}data/${name}${query}`, {
		cache: fresh || root === SYNCED_RELEASE_ROOT ? "no-store" : "no-cache",
		signal: AbortSignal.timeout(4500),
	});
	if (!res.ok) throw new Error(`${name}: HTTP ${res.status}`);
	return res.json();
}

export async function loadReleaseCatalog(root, fresh = false) {
	// The main branch can have an updated image for one model while Pages still serves the previous deployment.
	const results = await Promise.allSettled(catalogRoots(root).map(async (releaseRoot) => {
		const { releases } = await readCatalog(releaseRoot, "releases.json", fresh);
		if (!Array.isArray(releases)) throw new Error("Invalid firmware catalog");
		return { releases, releaseRoot };
	}));
	const catalogs = results.filter((result) => result.status === "fulfilled").map((result) => result.value);
	if (!catalogs.length) throw results[0].reason;

	const latest = new Map();
	for (const { releases, releaseRoot } of catalogs) {
		const byRadio = new Map();
		for (const release of releases) {
			if (!byRadio.has(release.board)) byRadio.set(release.board, []);
			byRadio.get(release.board).push(release);
		}
		for (const [radio, presets] of byRadio) {
			// Keep a model's presets and their download origin together. Identical catalogs favor Pages.
			const time = (presets.find((preset) => !preset.variant || preset.variant === "full") ?? presets[0]).git_time || 0;
			const current = latest.get(radio);
			if (!current || time > current.time || (time === current.time && presets.length > current.presets.length)) {
				latest.set(radio, { time, presets, releaseRoot });
			}
		}
	}
	return [...latest.values()].flatMap(({ presets, releaseRoot }) =>
		presets.map((preset) => ({ ...preset, releaseRoot })));
}

// An index and its binaries must travel together, including during a Pages deployment.
// Only reuse a pack for the exact same base digest, board, preset and version.
export async function loadFirmwareCatalog(root, fresh = false, previous = {}) {
	const roots = catalogRoots(root);
	const [releases, ...sources] = await Promise.all([
		loadReleaseCatalog(root, fresh),
		...roots.map(async (source) => [source, await readCatalog(source, "firmware-languages.json", fresh).catch(() => null)]),
	]);
	const indexes = new Map(sources);
	const languageImages = {};
	for (const base of releases) {
		const hash = base.sha256;
		const matches = (pack) => pack?.languages && pack.board === base.board &&
			pack.variant === (base.variant || "full") && pack.version === base.version;
		// Pages may have only part of a pack during deployment. Resolve each
		// language independently and keep the origin of those exact bytes.
		const candidates = [base.releaseRoot, ...roots.filter((r) => r !== base.releaseRoot)]
			.map((source) => ({ source, pack: indexes.get(source)?.[hash] }))
			.filter(({ pack }) => matches(pack));
		const cached = previous[hash];
		const images = {}, origins = {};
		for (const code of Object.keys(languages)) {
			const hit = candidates.find(({ pack }) => validLanguageImage(pack.languages[code]));
			if (hit) {
				images[code] = hit.pack.languages[code];
				origins[code] = hit.source;
			} else if (matches(cached) && validLanguageImage(cached.languages[code])) {
				images[code] = cached.languages[code];
				origins[code] = cached.origins?.[code] ?? cached.releaseRoot;
			}
		}
		if (Object.keys(images).length) languageImages[hash] = {
			board: base.board, variant: base.variant || "full", version: base.version, languages: images, origins,
		};
	}
	return { releases, languageImages };
}
