// SPDX-License-Identifier: MIT
// Copyright (c) 2026 lyra XE1POC (changes)

const modules = [
	["p25", "P25"], ["nxdn", "NXDN"], ["ysf", "YSF (System Fusion)"], ["m17", "M17"],
	["dstar", "D-STAR"], ["aprs", "APRS"], ["mdc1200", "MDC-1200"], ["rssi-graph", "RSSI"],
	["monitor-scan", "Frequency Scan", true], ["cw", "Morse", true], ["satellite", "Satellite", true],
];

const feature = (id) => id === "satellite" ? "SATELLITE_TLE" : id.toUpperCase().replaceAll("-", "_");
const featureSet = (value) => new Set(Array.isArray(value) ? value : String(value ?? "").split(","));

// A new installation includes the two signal tools. A custom upgrade preserves
// the exact switches reported by its image, including explicitly omitted tools.
export function moduleOmissions(off, features) {
	if (off === undefined && features === undefined) return new Set(["satellite"]);
	const disabled = featureSet(off);
	const enabled = featureSet(features);
	return new Set(modules
		.filter(([id, , experimental]) => disabled.has(feature(id)) || (experimental && !enabled.has(feature(id))))
		.map(([id]) => id));
}

export function availableModules(releases) {
	const known = new Set(releases.flatMap((r) => [...featureSet(r.features), ...featureSet(r.off)]));
	return modules.filter(([id, , experimental]) => !experimental || known.has(feature(id)));
}

export function moduleMissingDependency(id, omitted) {
	return ((id === "m17" || id === "dstar") && !omitted.has("satellite")) ||
		(id === "dstar" && omitted.has("p25")) ||
		(id === "m17" && ["p25", "nxdn", "ysf"].every((mode) => omitted.has(mode))) ||
		(id === "mdc1200" && omitted.has("aprs"));
}

export const moduleEnabled = (id, omitted) => !omitted.has(id) && !moduleMissingDependency(id, omitted);
export const isStandardPreset = (id) => ["p25-phase2", "full", "multimode", "dmr-fm"].includes(id);

export const SATELLITE_PRESET = "modes-p25-nxdn-ysf-satellite";
export const hasSatelliteTle = (release) => featureSet(release?.features).has("SATELLITE_TLE") &&
	!featureSet(release?.off).has("SATELLITE_TLE");

export const isPhase2Release = (release) => release?.variant === "p25-phase2" &&
	["dm32", "dm36"].includes(release.board) && featureSet(release.features).has("P25_PHASE2");

export function hasDstarGaussianTx(release) {
	if (!["dm32", "dm36"].includes(release?.board)) return false;
	const enabled = featureSet(release.features);
	return enabled.has("DSTAR") && enabled.has("DSTAR_TX_GMSK");
}

// Full installations and ordinary updates use the board-specific Phase 2
// package when published. An installed lean/custom selection remains a choice of
// its own; changing the picker later does not call this default again.
export function preferredFirmwarePreset(releases, board, installedPreset = null, installedFeatures = "", installedRelease = "") {
	const available = releases.filter((release) => release.board === board);
	const phase2 = available.some(isPhase2Release);
	// An ordinary update must not silently replace a working satellite
	// installation with the default Phase 2 image, which omits TLE.
	const installed = featureSet(installedFeatures);
	if (installed.has("SATELLITE_TLE") && installedPreset !== "custom") {
		const match = available.find((r) => (r.variant || "full") === installedPreset && hasSatelliteTle(r));
		return match ? installedPreset : "custom";
	}
	if (installedPreset === "custom") {
		// Current Phase 2 binaries stamp their release with -p25p2, but the
		// P25_PHASE2 capability is only added to the published manifest.
		if (phase2 && (installed.has("P25_PHASE2") || /-p25p2$/.test(installedRelease))) return "p25-phase2";
		// Released binaries can report preset=custom. Match the complete feature
		// set before treating an ordinary Full image as a user-customized build.
		const full = available.find((release) => (release.variant || "full") === "full");
		const enabled = featureSet(full?.features);
		if (full && installed.size === enabled.size && [...installed].every((name) => enabled.has(name)))
			return phase2 && !hasSatelliteTle(full) ? "p25-phase2" : "full";
		return "custom";
	}
	if (installedPreset && installedPreset !== "full" &&
		available.some((release) => (release.variant || "full") === installedPreset &&
			(installedPreset !== "p25-phase2" || isPhase2Release(release)))) return installedPreset;
	return phase2 ? "p25-phase2" : "full";
}

export function phase2Omissions(release) {
	if (!isPhase2Release(release)) return [];
	const enabled = featureSet(release.features);
	return ["M17", "DMR_REPLAY"].filter((name) => !enabled.has(name));
}

export function customFirmwareRelease(releases, omitted) {
	const matching = releases.filter((release) => {
		const preset = release.variant || "full";
		// The module picker has no Phase 2 switch. Never silently select a package
		// that trades replay or another mode for TDMA reception.
		if (preset === "p25-phase2") return false;
		if (!isStandardPreset(preset) && !preset.startsWith("modes-")) return false;
		const enabled = featureSet(release.features);
		return modules.every(([id]) => enabled.has(feature(id)) === moduleEnabled(id, omitted));
	});
	// A mode build and a standard preset can enable the same modules.
	return matching.find(r => (r.variant || "full") === "full") || matching.find(r => r.variant?.startsWith("modes-")) || matching[0];
}

export function localBuildCommand(omitted, language = null) {
	const command = ["python3 tools/build_current.py"];
	for (const [id] of modules) {
		if (id === "satellite" && !omitted.has(id)) command.push(`--with ${id}`);
		if (id !== "satellite" && omitted.has(id)) command.push(`--without ${id}`);
	}
	// An unqualified build now produces Full with TLE. Preserve a custom
	// selection that explicitly excludes only the satellite module.
	if (command.length === 1 && omitted.has("satellite")) command.push("--without satellite");
	if (language && language !== "original") {
		if (!["en", "es", "ja", "ko", "ru"].includes(language)) throw new RangeError("Invalid language");
		command[0] = "python3 tools/languages/custom.py --lang " + language;
	}
	return command.join(" ");
}
