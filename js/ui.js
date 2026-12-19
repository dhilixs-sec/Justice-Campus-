/* Safe UI helpers: XSS-proof escaping, badges, dates, modals, toasts, stepper */
import { icons } from "./icons.js";
import { tStatus } from "./i18n.js";

export const STAGES = ["Submitted", "Under Review", "In Progress", "Resolved", "Closed"];
export const CATEGORIES = [
  "Bullying",
  "Harassment",
  "Discrimination",
  "Academic Issues",
  "Hostel Issues",
  "Campus Facilities",
  "Other Issues",
];

export function esc(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function initials(name) {
  return String(name || "?")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");
}

export function fmtDate(iso, withTime = false) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  const opts = { day: "2-digit", month: "short", year: "numeric" };
  if (withTime) {
    opts.hour = "2-digit";
    opts.minute = "2-digit";
  }
  return d.toLocaleString("en-IN", opts);
}

export function statusBadge(status) {
  const cls = "badge-" + String(status).toLowerCase().replace(/\s+/g, "-");
  return `<span class="badge ${esc(cls)}"><span class="badge-dot"></span>${esc(tStatus(status))}</span>`;
}

export function priorityBadge(priority) {
  const cls = "badge-" + String(priority).toLowerCase();
  return `<span class="badge ${esc(cls)}">${esc(priority)}</span>`;
}

export function stepperHTML(currentStatus) {
  const idx = STAGES.indexOf(currentStatus);
  return `
    <div class="stage-stepper" role="list" aria-label="Complaint tracking stages">
      ${STAGES.map((st, i) => {
        const state = i < idx ? "done" : i === idx ? "current" : "";
        return `
          <div class="stage-step ${state}" role="listitem">
            <div class="stage-step-bar"></div>
            <div class="stage-step-label">${esc(tStatus(st))}</div>
          </div>
        `;
      }).join("")}
    </div>
  `;
}

export function timelineHTML(items = []) {
  if (!items.length) {
    return `<p class="muted">No timeline actions recorded yet.</p>`;
  }
  return `
    <div class="timeline">
      ${items.map((item) => `
        <div class="timeline-item">
          <span class="timeline-dot role-${esc(item.actor_role)}"></span>
          <div class="timeline-meta">
            <strong>${esc(item.actor_label)}</strong>
            <span>•</span>
            <span>${esc(fmtDate(item.created_at, true))}</span>
            ${statusBadge(item.status)}
            ${item.is_internal ? `<span class="badge badge-closed">Internal Note</span>` : ""}
          </div>
          <div class="timeline-title">${esc(item.action_title)}</div>
          ${item.note ? `<div class="timeline-note">${esc(item.note)}</div>` : ""}
        </div>
      `).join("")}
    </div>
  `;
}

export function toast(message, kind = "info") {
  const root = document.getElementById("toast-root");
  if (!root) return;
  const el = document.createElement("div");
  el.className = `toast toast-${kind}`;
  const icon = kind === "error" ? icons.alert : kind === "success" ? icons.check : icons.bell;
  el.innerHTML = `${icon}<span>${esc(message)}</span>`;
  root.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 240ms ease";
    setTimeout(() => el.remove(), 260);
  }, 4200);
}

export function openModal({ title, bodyHTML, footerHTML = "", small = false, onMount }) {
  const root = document.getElementById("modal-root");
  if (!root) return;
  root.innerHTML = `
    <div class="modal-backdrop" id="active-modal-backdrop" role="dialog" aria-modal="true">
      <div class="modal-panel ${small ? "modal-sm" : ""}">
        <div class="modal-head">
          <h3>${title}</h3>
          <button class="icon-btn" id="active-modal-close" aria-label="Close modal">${icons.x}</button>
        </div>
        <div class="modal-body">${bodyHTML}</div>
        ${footerHTML ? `<div class="modal-foot">${footerHTML}</div>` : ""}
      </div>
    </div>
  `;
  const close = () => closeModal();
  root.querySelector("#active-modal-close")?.addEventListener("click", close);
  root.querySelector("#active-modal-backdrop")?.addEventListener("click", (e) => {
    if (e.target.id === "active-modal-backdrop") close();
  });
  const onEsc = (e) => {
    if (e.key === "Escape") {
      close();
      document.removeEventListener("keydown", onEsc);
    }
  };
  document.addEventListener("keydown", onEsc);
  onMount?.(root.querySelector(".modal-panel"), close);
}

export function closeModal() {
  const root = document.getElementById("modal-root");
  if (root) root.innerHTML = "";
}

export function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ filename: file.name, content_type: file.type, data_base64: reader.result });
    reader.onerror = () => reject(new Error("Failed to read file."));
    reader.readAsDataURL(file);
  });
}
