// SPDX-License-Identifier: MIT
// Copyright (c) 2026 lyra XE1POC

import { datedName, fromBytes, saveBytes } from "./files.js";
import { validate } from "../codeplug/model.js";
import { decryptBackup, encryptBackup } from "../codeplug/protected-backup.js";

const available = () => Boolean(globalThis.crypto?.subtle);

export const protectedPart = {
	saveItems(api) {
		if (!available()) return [];
		return [[api.t("editor.protected.save"), () => {
			const errors = validate(api.model).filter((p) => p.level === "error");
			if (errors.length) return api.say(api.t("editor.err.fix_first", { n: errors.length }), "bad");
			passwordDialog(api, true, async (password) => {
				const image = api.encode();
				try {
					const bytes = await encryptBackup(saveBytes(image), password);
					return () => api.download(`${datedName(api.fileName)}.rfcps`, bytes);
				} finally {
					image.bytes.fill(0);
				}
			});
		}]];
	},
	async openText(file, name, api) {
		if (file.kind !== "protected") return false;
		if (!available()) {
			api.say(api.t("editor.protected.unavailable"), "bad");
			return true;
		}
		passwordDialog(api, false, async (password) => {
			const bytes = await decryptBackup(file.bytes, password);
			try {
				const parsed = fromBytes(bytes);
				if (parsed.kind !== "image") throw new Error("Invalid codeplug image");
				const model = api.decode(parsed.image);
				return () => {
					api.load(model, name.replace(/\.rfcps$/i, ""));
					api.say(api.t("editor.opened", { name }), "ok");
				};
			} finally {
				bytes.fill(0);
			}
		});
		return true;
	},
};

function passwordDialog(api, writing, execute) {
	const { h, t } = api;
	const input = h("input", { type: "password", id: "backup-password", autocomplete: "new-password" });
	const confirm = writing ? h("input", { type: "password", id: "backup-confirm", autocomplete: "new-password" }) : null;
	const error = h("p", { class: "ed-err", "aria-live": "polite" });
	const row = (field, label) => h("div", { class: "form-row" }, h("label", { for: field.id }, t(label)), field);
	const body = [h("p", {}, t(writing ? "editor.protected.save_help" : "editor.protected.open_help")),
		row(input, "editor.protected.password"), ...(confirm ? [row(confirm, "editor.protected.confirm")] : []), error];
	let pending = false;
	const modal = api.dialog(t(writing ? "editor.protected.save" : "editor.protected.open"), body,
		t(writing ? "editor.save" : "editor.protected.open"), async (close) => {
			if (pending) return;
			if (!input.value || (confirm && input.value !== confirm.value)) {
				error.textContent = t(writing ? "editor.protected.mismatch" : "editor.protected.password_required");
				return;
			}
			pending = true;
			error.textContent = "";
			try {
				const apply = await execute(input.value);
				if (modal.open) {
					close();
					apply();
				}
			} catch {
				if (modal.open) error.textContent = t(writing ? "editor.protected.save_error" : "editor.protected.open_error");
			} finally {
				pending = false;
			}
		}, () => {
			input.value = "";
			if (confirm) confirm.value = "";
		});
}
