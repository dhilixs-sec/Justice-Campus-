/* Protected Student Dashboard — JUSTICE CAMPUS */
import { api } from "../api.js";
import { icons } from "../icons.js";
import { bindLangButtons, langToggleHTML, setLang, t, tCat, tStatus } from "../i18n.js";
import {
  CATEGORIES,
  esc,
  fileToBase64,
  fmtDate,
  initials,
  openModal,
  priorityBadge,
  STAGES,
  statusBadge,
  stepperHTML,
  timelineHTML,
  toast,
} from "../ui.js";

export function renderStudentDashboard(container, { user, section = "overview", navigate, onLogout, onUserUpdate, wsOnline, unreadCount, onNotifChange }) {
  let activeSection = section || "overview";
  let policy = { allow_anonymous_reporting: true, anonymous_allowed_categories: [] };

  const navItems = [
    { id: "overview", icon: icons.home, label: t("dash_overview") },
    { id: "submit", icon: icons.plus, label: t("dash_submit") },
    { id: "track", icon: icons.search, label: t("dash_track") },
    { id: "history", icon: icons.history, label: t("dash_history") },
    { id: "notifications", icon: icons.bell, label: t("dash_notifications"), count: unreadCount },
    { id: "profile", icon: icons.user, label: t("dash_profile") },
  ];

  const shell = () => {
    container.innerHTML = `
      <div class="dash-shell">
        <div class="sidebar-overlay" id="sidebar-overlay"></div>
        <aside class="sidebar" id="sidebar">
          <div class="sidebar-head">
            <div class="brand-lockup" id="sb-brand">
              <div class="brand-crest">${icons.scales}</div>
              <div>
                <div class="brand-name">${esc(t("brand"))}</div>
                <div class="brand-sub">Student Portal</div>
              </div>
            </div>
          </div>
          <div class="sidebar-role-chip">${icons.shield} Protected Student Session</div>
          <nav class="sidebar-nav">
            ${navItems.map((it) => `
              <button class="nav-item ${activeSection === it.id ? "active" : ""}" data-sec="${it.id}">
                ${it.icon}
                <span>${esc(it.label)}</span>
                ${it.count > 0 ? `<span class="nav-count" id="sb-notif-count">${it.count}</span>` : ""}
              </button>
            `).join("")}
          </nav>
          <div class="sidebar-foot">
            <div class="user-mini">
              <div class="user-avatar">${esc(initials(user.full_name))}</div>
              <div class="user-meta">
                <div class="name">${esc(user.full_name)}</div>
                <div class="sub">${esc(user.register_number || user.email)}</div>
              </div>
            </div>
            <div class="flex gap-2">
              <button class="btn btn-outline-light btn-sm" style="flex:1;" id="sb-home">${icons.home} ${esc(t("home_link"))}</button>
              <button class="btn btn-gold btn-sm" style="flex:1;" id="sb-logout">${icons.logout} ${esc(t("sign_out"))}</button>
            </div>
          </div>
        </aside>

        <div class="dash-main">
          <header class="topbar">
            <div class="topbar-left">
              <button class="menu-burger" id="menu-burger" aria-label="Open sidebar">${icons.menu}</button>
              <h2 class="topbar-title" id="topbar-title">${esc(navItems.find((n) => n.id === activeSection)?.label || "Student Dashboard")}</h2>
            </div>
            <div class="topbar-right">
              <span class="live-pill"><span class="live-dot ${wsOnline ? "online" : ""}" id="live-dot"></span><span id="live-label">${esc(wsOnline ? t("live_online") : t("live_offline"))}</span></span>
              ${langToggleHTML(false)}
              <button class="icon-btn" id="topbar-bell" aria-label="Notifications">
                ${icons.bell}
                ${unreadCount > 0 ? `<span class="dot-badge" id="tb-notif-badge">${unreadCount}</span>` : ""}
              </button>
            </div>
          </header>
          <main class="dash-content" id="dash-content">
            <p class="muted">Loading…</p>
          </main>
        </div>
      </div>
    `;

    bindLangButtons(container);
    const sb = container.querySelector("#sidebar");
    const ov = container.querySelector("#sidebar-overlay");
    const closeSb = () => { sb?.classList.remove("open"); ov?.classList.remove("open"); };
    container.querySelector("#menu-burger")?.addEventListener("click", () => {
      sb?.classList.toggle("open");
      ov?.classList.toggle("open");
    });
    ov?.addEventListener("click", closeSb);
    container.querySelector("#sb-brand")?.addEventListener("click", () => navigate("/"));
    container.querySelector("#sb-home")?.addEventListener("click", () => navigate("/"));
    container.querySelector("#sb-logout")?.addEventListener("click", onLogout);
    container.querySelector("#topbar-bell")?.addEventListener("click", () => switchSection("notifications"));
    container.querySelectorAll(".sidebar-nav .nav-item").forEach((b) => {
      b.addEventListener("click", () => {
        closeSb();
        switchSection(b.dataset.sec);
      });
    });
  };

  const switchSection = (sec) => {
    activeSection = sec;
    history.replaceState(null, "", `/student${sec === "overview" ? "" : "/" + sec}`);
    shell();
    loadSection();
  };

  const openDetailModal = async (code) => {
    try {
      const { complaint: c } = await api.get(`/api/complaints/${encodeURIComponent(code)}`);
      openModal({
        title: `<span class="code-chip">${esc(c.complaint_code)}</span> ${c.is_demo ? '<span class="badge badge-demo">DEMO</span>' : ""}`,
        bodyHTML: `
          <h3 style="font-size:1.18rem;margin-bottom:8px;">${esc(c.title)}</h3>
          <div class="flex gap-2 flex-wrap mb-3">
            ${statusBadge(c.status)}
            ${priorityBadge(c.priority)}
            <span class="badge badge-low">${esc(tCat(c.category))}</span>
            ${c.is_anonymous ? `<span class="badge badge-anon">${icons.eyeOff} Anonymous</span>` : ""}
            ${c.is_escalated ? `<span class="badge badge-escalated">${icons.flame} Escalated</span>` : ""}
          </div>

          ${stepperHTML(c.status)}

          <div class="info-grid mb-4" style="background:var(--half-white);padding:14px;border-radius:8px;border:1px solid var(--taupe-200);">
            <div class="info-item"><label>Assigned Authority</label><div class="val">${esc(c.assigned_authority_name)}</div></div>
            <div class="info-item"><label>Location</label><div class="val">${esc(c.location || "Not specified")}</div></div>
            <div class="info-item"><label>Submitted On</label><div class="val">${esc(fmtDate(c.created_at, true))}</div></div>
            <div class="info-item"><label>Last Updated</label><div class="val">${esc(fmtDate(c.updated_at, true))}</div></div>
          </div>

          <div class="mb-4">
            <h4 style="font-size:0.95rem;margin-bottom:6px;">Complaint Description</h4>
            <p style="font-size:0.92rem;color:var(--charcoal-800);white-space:pre-line;">${esc(c.description)}</p>
          </div>

          ${c.resolution_notes ? `<div class="banner banner-success mb-4">${icons.check}<div><strong>Resolution Note:</strong> ${esc(c.resolution_notes)}</div></div>` : ""}

          ${c.evidence_files.length ? `
            <div class="mb-4">
              <h4 style="font-size:0.95rem;margin-bottom:8px;">Supporting Evidence</h4>
              <div class="file-list">
                ${c.evidence_files.map((ev) => `
                  <div class="file-chip">
                    <span class="flex items-center gap-2">${icons.paperclip} ${esc(ev.original_filename)} <span class="muted">(${Math.max(1, Math.round(ev.size_bytes / 1024))} KB)</span></span>
                    <a class="btn btn-outline btn-sm" href="/api/complaints/${encodeURIComponent(c.complaint_code)}/evidence/${ev.id}" target="_blank" rel="noopener">${icons.download} Download</a>
                  </div>
                `).join("")}
              </div>
            </div>
          ` : ""}

          <div class="mb-4">
            <h4 style="font-size:0.95rem;margin-bottom:12px;">Action Timeline</h4>
            ${timelineHTML(c.timeline)}
          </div>

          ${c.status !== "Closed" ? `
            <form id="followup-form" style="padding-top:14px;border-top:1px solid var(--taupe-200);">
              <div class="form-field">
                <label for="fu-note">Add Follow-up Information</label>
                <textarea class="textarea" id="fu-note" style="min-height:76px;" required minlength="3" placeholder="Share additional context or updates with the reviewing authority…"></textarea>
              </div>
              <button class="btn btn-primary btn-sm mt-2" type="submit">${icons.plus} Post Follow-up</button>
            </form>
          ` : ""}
        `,
        footerHTML: `
          <a class="btn btn-outline" href="/api/complaints/${encodeURIComponent(c.complaint_code)}/report" target="_blank" rel="noopener">${icons.printer} Download Report</a>
          <button class="btn btn-primary" id="modal-done">Close</button>
        `,
        onMount: (panel, close) => {
          panel.querySelector("#modal-done")?.addEventListener("click", close);
          panel.querySelector("#followup-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            const note = panel.querySelector("#fu-note").value.trim();
            if (!note) return;
            try {
              await api.post(`/api/complaints/${encodeURIComponent(c.complaint_code)}/follow-up`, { note });
              toast("Follow-up posted to timeline.", "success");
              openDetailModal(c.complaint_code);
            } catch (err) {
              toast(err.message, "error");
            }
          });
        },
      });
    } catch (err) {
      toast(err.message, "error");
    }
  };

  const renderComplaintsTable = (rows, emptyTitle = "No complaints yet") => {
    if (!rows.length) {
      return `
        <div class="empty-state">
          ${icons.clipboard}
          <h4>${esc(emptyTitle)}</h4>
          <p style="font-size:0.88rem;margin-bottom:14px;">Submit a grievance anytime — every report receives a unique tracking ID.</p>
          <button class="btn btn-gold btn-sm" data-goto-submit>${icons.plus} ${esc(t("dash_submit"))}</button>
        </div>
      `;
    }
    return `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Complaint ID</th>
              <th>Title</th>
              <th>Category</th>
              <th>Status</th>
              <th>Submitted</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${rows.map((c) => `
              <tr>
                <td>
                  <span class="code-chip">${esc(c.complaint_code)}</span>
                  ${c.is_demo ? `<span class="badge badge-demo" style="margin-left:4px;">DEMO</span>` : ""}
                </td>
                <td>
                  <div class="cell-title">${esc(c.title)}</div>
                  <div class="cell-sub">
                    ${esc(c.assigned_authority_name)}
                    ${c.is_anonymous ? " · Anonymous" : ""}
                    ${c.is_escalated ? ` · <span style="color:var(--danger-fg);font-weight:700;">Escalated</span>` : ""}
                  </div>
                </td>
                <td>${esc(tCat(c.category))}</td>
                <td>${statusBadge(c.status)}</td>
                <td class="muted" style="white-space:nowrap;">${esc(fmtDate(c.created_at))}</td>
                <td style="text-align:right;white-space:nowrap;">
                  <button class="btn btn-outline btn-sm" data-open-code="${esc(c.complaint_code)}">Track</button>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  };

  const bindTableLinks = (el) => {
    el.querySelectorAll("[data-open-code]").forEach((b) => b.addEventListener("click", () => openDetailModal(b.dataset.openCode)));
    el.querySelectorAll("[data-goto-submit]").forEach((b) => b.addEventListener("click", () => switchSection("submit")));
  };

  const loadSection = async () => {
    const content = container.querySelector("#dash-content");
    if (!content) return;

    try {
      const meta = await api.get("/api/public/meta");
      policy = meta.policy || policy;
    } catch { /* fallback */ }

    if (activeSection === "overview") {
      const [summary, list] = await Promise.all([
        api.get("/api/complaints/summary"),
        api.get("/api/complaints/mine"),
      ]);
      const recent = list.complaints.slice(0, 6);
      const hasDemo = list.complaints.some((c) => c.is_demo);

      content.innerHTML = `
        <div class="flex items-center justify-between flex-wrap gap-3 mb-4">
          <div>
            <h1 style="font-size:1.6rem;">Welcome, ${esc(user.full_name.split(" ")[0])}</h1>
            <p class="muted" style="font-size:0.9rem;">${esc(user.academic_dept || "")} · ${esc(user.year_of_study || "")} · Confidential Student Space</p>
          </div>
          <button class="btn btn-gold" id="ov-new-btn">${icons.plus} ${esc(t("dash_submit"))}</button>
        </div>

        ${hasDemo ? `<div class="banner banner-gold mb-4">${icons.info}<span>Records tagged <strong>DEMO</strong> are sample entries for portal demonstration only. Your real submissions are stored separately without the DEMO label.</span></div>` : ""}

        <div class="kpi-grid">
          <div class="kpi-card accent-charcoal anim-in"><div class="kpi-label">Total Submitted</div><div class="kpi-value">${summary.total}</div><div class="kpi-sub">Your personal grievances</div></div>
          <div class="kpi-card accent-gold anim-in anim-d1"><div class="kpi-label">Active Cases</div><div class="kpi-value">${summary.active}</div><div class="kpi-sub">Submitted, review or in progress</div></div>
          <div class="kpi-card accent-sage anim-in anim-d2"><div class="kpi-label">Resolved & Closed</div><div class="kpi-value">${summary.resolved + summary.closed}</div><div class="kpi-sub">Completed resolutions</div></div>
          <div class="kpi-card accent-danger anim-in anim-d3"><div class="kpi-label">Escalated</div><div class="kpi-value">${summary.escalated}</div><div class="kpi-sub">Prioritized for fast review</div></div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3>Recent Grievances</h3>
            <button class="btn btn-ghost btn-sm" id="ov-see-all">View All ${icons.arrowRight}</button>
          </div>
          ${renderComplaintsTable(recent)}
        </div>
      `;
      content.querySelector("#ov-new-btn")?.addEventListener("click", () => switchSection("submit"));
      content.querySelector("#ov-see-all")?.addEventListener("click", () => switchSection("history"));
      bindTableLinks(content);
      return;
    }

    if (activeSection === "submit") {
      let pendingFiles = [];
      let lastSuggested = null;
      const anonCats = new Set(policy.anonymous_allowed_categories || []);

      content.innerHTML = `
        <div class="card anim-in" style="max-width:860px;">
          <div class="card-header">
            <div>
              <h3>File a New Grievance</h3>
              <p class="muted" style="font-size:0.82rem;margin-top:2px;">Your complaint is encrypted in transit, assigned a unique tracking ID, and accessible only to you and authorized handlers.</p>
            </div>
          </div>
          <form class="card-pad" id="submit-complaint-form">
            <div class="form-grid">
              <div class="form-field full">
                <label for="sc-title">Complaint Title</label>
                <input class="input" id="sc-title" name="title" required minlength="5" maxlength="180" placeholder="Brief summary of the issue (English or தமிழ்)" />
              </div>

              <div class="form-field full">
                <label for="sc-desc">Detailed Description</label>
                <textarea class="textarea" id="sc-desc" name="description" required minlength="20" maxlength="5000" style="min-height:140px;" placeholder="Explain what happened, who was involved, and what resolution you seek… (Supports English & Tamil)"></textarea>
              </div>

              <div class="form-field full" id="ai-suggestion-wrap" style="display:none;"></div>

              <div class="form-field">
                <label for="sc-cat">Complaint Category</label>
                <select class="select" id="sc-cat" name="category" required>
                  ${CATEGORIES.map((cat) => `<option value="${esc(cat)}">${esc(tCat(cat))}</option>`).join("")}
                </select>
              </div>

              <div class="form-field">
                <label for="sc-prio">Urgency / Priority</label>
                <select class="select" id="sc-prio" name="priority">
                  <option value="Low">Low</option>
                  <option value="Medium" selected>Medium</option>
                  <option value="High">High</option>
                  <option value="Critical">Critical</option>
                </select>
              </div>

              <div class="form-field">
                <label for="sc-loc">Campus Location (Optional)</label>
                <input class="input" id="sc-loc" name="location" maxlength="180" placeholder="e.g., Block B, Hostel 2, Library" />
              </div>

              <div class="form-field">
                <label for="sc-date">Incident Date (Optional)</label>
                <input class="input" id="sc-date" name="incident_date" type="date" />
              </div>

              <div class="form-field full">
                <label>Supporting Evidence (Optional — max 3 files, 5 MB each: PNG, JPG, PDF, TXT)</label>
                <div class="dropzone" id="evidence-dropzone">
                  ${icons.upload}
                  <div style="font-weight:600;font-size:0.88rem;margin-top:6px;">Click to attach screenshots, photos, or PDF documents</div>
                  <div class="muted" style="font-size:0.76rem;margin-top:2px;">Files are validated by magic bytes and stored outside the public web root.</div>
                  <input type="file" id="evidence-input" multiple accept=".png,.jpg,.jpeg,.pdf,.txt" style="display:none;" />
                </div>
                <div class="file-list" id="evidence-list"></div>
              </div>

              <div class="form-field full">
                <label class="checkbox-row" id="anon-wrap">
                  <input type="checkbox" id="sc-anon" name="is_anonymous" />
                  <div>
                    <strong style="font-size:0.88rem;">Submit Anonymously (Where Institution Policy Permits)</strong>
                    <div class="hint" id="anon-hint">Your identity stays masked from department reviewers; you can still track updates privately in your account.</div>
                  </div>
                </label>
              </div>

              <div class="form-field full flex gap-3 flex-wrap">
                <button class="btn btn-gold btn-lg" type="submit" id="sc-submit">${icons.shield} Submit Grievance</button>
                <button class="btn btn-outline btn-lg" type="button" id="ai-check-btn">${icons.sparkle} Suggest Category (AI)</button>
              </div>
            </div>
          </form>
        </div>
      `;

      const catSel = content.querySelector("#sc-cat");
      const prioSel = content.querySelector("#sc-prio");
      const anonCheck = content.querySelector("#sc-anon");
      const anonHint = content.querySelector("#anon-hint");

      const updateAnonPolicy = () => {
        const cat = catSel.value;
        const allowed = policy.allow_anonymous_reporting && anonCats.has(cat);
        anonCheck.disabled = !allowed;
        if (!allowed) {
          anonCheck.checked = false;
          anonHint.textContent = `Under institution policy, anonymous reporting is disabled for '${cat}' so authorities can verify academic/hostel records.`;
        } else {
          anonHint.textContent = "Your identity will be masked from reviewers. Only the Chief Grievance Officer can unmask with an audited justification.";
        }
      };
      catSel.addEventListener("change", updateAnonPolicy);
      updateAnonPolicy();

      let aiTimer = null;
      const runAiSuggest = async () => {
        const title = content.querySelector("#sc-title").value.trim();
        const description = content.querySelector("#sc-desc").value.trim();
        const wrap = content.querySelector("#ai-suggestion-wrap");
        if ((title + description).length < 10) {
          wrap.style.display = "none";
          return;
        }
        try {
          const res = await api.post("/api/public/suggest-category", { title, description });
          lastSuggested = res.suggested_category;
          const pct = Math.round((res.confidence || 0) * 100);
          wrap.style.display = "block";
          wrap.innerHTML = `
            <div class="ai-box">
              <div>
                <div class="ai-box-title">${icons.sparkle} AI Suggestion: ${esc(tCat(res.suggested_category))} · Priority: ${esc(res.suggested_priority)} (${pct}% match)</div>
                <div class="ai-box-sub">${res.matched_keywords?.length ? `Detected cues: ${esc(res.matched_keywords.join(", "))}` : "Processed privately on campus server."}</div>
              </div>
              <button type="button" class="btn btn-primary btn-sm" id="apply-ai-btn">Apply Suggestion</button>
            </div>
          `;
          wrap.querySelector("#apply-ai-btn")?.addEventListener("click", () => {
            catSel.value = res.suggested_category;
            prioSel.value = res.suggested_priority;
            updateAnonPolicy();
            toast(`Applied category: ${res.suggested_category}`, "success");
          });
        } catch { /* silent */ }
      };

      const scheduleAi = () => {
        clearTimeout(aiTimer);
        aiTimer = setTimeout(runAiSuggest, 550);
      };
      content.querySelector("#sc-title").addEventListener("input", scheduleAi);
      content.querySelector("#sc-desc").addEventListener("input", scheduleAi);
      content.querySelector("#ai-check-btn").addEventListener("click", runAiSuggest);

      const dz = content.querySelector("#evidence-dropzone");
      const fileInput = content.querySelector("#evidence-input");
      const fileList = content.querySelector("#evidence-list");

      const paintFiles = () => {
        fileList.innerHTML = pendingFiles.map((f, idx) => `
          <div class="file-chip">
            <span class="flex items-center gap-2">${icons.paperclip} ${esc(f.name)} <span class="muted">(${Math.max(1, Math.round(f.size / 1024))} KB)</span></span>
            <button type="button" class="btn btn-ghost btn-sm" data-rm-file="${idx}">${icons.trash}</button>
          </div>
        `).join("");
        fileList.querySelectorAll("[data-rm-file]").forEach((b) => {
          b.addEventListener("click", () => {
            pendingFiles.splice(Number(b.dataset.rmFile), 1);
            paintFiles();
          });
        });
      };

      dz.addEventListener("click", () => fileInput.click());
      fileInput.addEventListener("change", () => {
        const chosen = Array.from(fileInput.files || []);
        for (const f of chosen) {
          if (pendingFiles.length >= 3) {
            toast("Maximum 3 evidence files allowed.", "error");
            break;
          }
          if (f.size > 5 * 1024 * 1024) {
            toast(`${f.name} exceeds 5 MB limit.`, "error");
            continue;
          }
          pendingFiles.push(f);
        }
        fileInput.value = "";
        paintFiles();
      });

      content.querySelector("#submit-complaint-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const btn = content.querySelector("#sc-submit");
        btn.disabled = true;
        try {
          const encoded = await Promise.all(pendingFiles.map(fileToBase64));
          const fd = new FormData(e.target);
          const res = await api.post("/api/complaints", {
            title: String(fd.get("title") || "").trim(),
            description: String(fd.get("description") || "").trim(),
            category: catSel.value,
            suggested_category: lastSuggested,
            priority: prioSel.value,
            location: String(fd.get("location") || "").trim(),
            incident_date: String(fd.get("incident_date") || "").trim() || null,
            is_anonymous: anonCheck.checked,
            evidence: encoded,
          });
          toast(`Submitted! Your Complaint ID is ${res.complaint.complaint_code}`, "success");
          await openDetailModal(res.complaint.complaint_code);
          switchSection("history");
        } catch (err) {
          toast(err.message, "error");
        } finally {
          btn.disabled = false;
        }
      });
      return;
    }

    if (activeSection === "track") {
      content.innerHTML = `
        <div class="card card-pad anim-in mb-4" style="max-width:740px;">
          <h3 style="margin-bottom:6px;">Track Your Grievance</h3>
          <p class="muted" style="font-size:0.86rem;margin-bottom:16px;">Enter your unique Complaint ID (e.g., <span class="mono">JC-2026-0001</span>). Access is strictly restricted to complaints submitted by your account.</p>
          <form id="track-form" class="flex gap-2 flex-wrap">
            <input class="input" id="track-code" placeholder="JC-2026-XXXX" style="flex:1;min-width:220px;font-family:var(--font-mono);" required />
            <button class="btn btn-primary" type="submit">${icons.search} Track Status</button>
          </form>
        </div>
        <div id="track-result"></div>
      `;
      content.querySelector("#track-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const code = content.querySelector("#track-code").value.trim().toUpperCase();
        const target = content.querySelector("#track-result");
        try {
          const { complaint: c } = await api.get(`/api/complaints/${encodeURIComponent(code)}`);
          target.innerHTML = `
            <div class="card card-pad anim-in">
              <div class="flex items-center justify-between flex-wrap gap-2 mb-3">
                <div class="flex items-center gap-2 flex-wrap">
                  <span class="code-chip">${esc(c.complaint_code)}</span>
                  ${c.is_demo ? `<span class="badge badge-demo">DEMO</span>` : ""}
                  ${statusBadge(c.status)}
                  ${c.is_escalated ? `<span class="badge badge-escalated">${icons.flame} Escalated</span>` : ""}
                </div>
                <div class="flex gap-2">
                  <a class="btn btn-outline btn-sm" href="/api/complaints/${encodeURIComponent(c.complaint_code)}/report" target="_blank" rel="noopener">${icons.printer} Report</a>
                  <button class="btn btn-gold btn-sm" id="tr-full-modal">Open Details</button>
                </div>
              </div>
              <h3 style="margin-bottom:6px;">${esc(c.title)}</h3>
              <p class="muted" style="font-size:0.86rem;">Assigned to <strong>${esc(c.assigned_authority_name)}</strong> · ${esc(tCat(c.category))}</p>
              ${stepperHTML(c.status)}
              <h4 style="font-size:0.95rem;margin-bottom:12px;">Action Timeline</h4>
              ${timelineHTML(c.timeline)}
            </div>
          `;
          target.querySelector("#tr-full-modal")?.addEventListener("click", () => openDetailModal(c.complaint_code));
        } catch (err) {
          target.innerHTML = `<div class="banner banner-danger">${icons.alert}<span>${esc(err.message)}</span></div>`;
        }
      });
      return;
    }

    if (activeSection === "history") {
      const renderList = async (params = {}) => {
        const qs = new URLSearchParams();
        if (params.status) qs.set("status", params.status);
        if (params.category) qs.set("category", params.category);
        if (params.q) qs.set("q", params.q);
        const { complaints } = await api.get(`/api/complaints/mine${qs.toString() ? "?" + qs : ""}`);
        const host = content.querySelector("#history-table-host");
        if (host) {
          host.innerHTML = renderComplaintsTable(complaints, "No matching complaints");
          bindTableLinks(host);
        }
      };

      content.innerHTML = `
        <div class="card anim-in">
          <div class="card-header">
            <h3>My Complaint History</h3>
            <button class="btn btn-gold btn-sm" id="hist-new-btn">${icons.plus} New Complaint</button>
          </div>
          <div class="table-toolbar">
            <input class="input search-box" id="h-search" placeholder="Search by ID or title…" />
            <select class="select" id="h-cat" style="width:auto;">
              <option value="">All Categories</option>
              ${CATEGORIES.map((c) => `<option value="${esc(c)}">${esc(tCat(c))}</option>`).join("")}
            </select>
            <select class="select" id="h-status" style="width:auto;">
              <option value="">All Statuses</option>
              ${STAGES.map((s) => `<option value="${esc(s)}">${esc(tStatus(s))}</option>`).join("")}
            </select>
          </div>
          <div id="history-table-host"><p class="muted" style="padding:20px;">Loading…</p></div>
        </div>
      `;
      content.querySelector("#hist-new-btn")?.addEventListener("click", () => switchSection("submit"));
      const trigger = () => renderList({
        q: content.querySelector("#h-search").value.trim(),
        category: content.querySelector("#h-cat").value,
        status: content.querySelector("#h-status").value,
      });
      content.querySelector("#h-search").addEventListener("input", trigger);
      content.querySelector("#h-cat").addEventListener("change", trigger);
      content.querySelector("#h-status").addEventListener("change", trigger);
      await renderList();
      return;
    }

    if (activeSection === "notifications") {
      const data = await api.get("/api/notifications");
      onNotifChange?.(data.unread_count);
      content.innerHTML = `
        <div class="card anim-in">
          <div class="card-header">
            <h3>Notification Updates</h3>
            ${data.unread_count > 0 ? `<button class="btn btn-outline btn-sm" id="mark-all-read">${icons.check} Mark All Read</button>` : ""}
          </div>
          ${data.notifications.length ? data.notifications.map((n) => `
            <div class="notif-item ${n.is_read ? "" : "unread"}">
              <div>
                <div class="notif-title">${esc(n.title)} ${!n.is_read ? `<span class="badge badge-medium" style="margin-left:6px;">New</span>` : ""}</div>
                <div class="notif-msg">${esc(n.message)}</div>
                <div class="notif-time">${esc(fmtDate(n.created_at, true))}</div>
              </div>
              <div class="flex gap-2">
                ${n.complaint_code ? `<button class="btn btn-outline btn-sm" data-open-code="${esc(n.complaint_code)}">View</button>` : ""}
                ${!n.is_read ? `<button class="btn btn-ghost btn-sm" data-mark-read="${n.id}">Read</button>` : ""}
              </div>
            </div>
          `).join("") : `<div class="empty-state">${icons.bell}<h4>You're all caught up</h4><p>Status updates and escalation alerts will appear here in real time.</p></div>`}
        </div>
      `;
      bindTableLinks(content);
      content.querySelector("#mark-all-read")?.addEventListener("click", async () => {
        await api.post("/api/notifications/read-all", {});
        onNotifChange?.(0);
        loadSection();
      });
      content.querySelectorAll("[data-mark-read]").forEach((b) => {
        b.addEventListener("click", async () => {
          await api.post(`/api/notifications/${b.dataset.markRead}/read`, {});
          const refreshed = await api.get("/api/notifications");
          onNotifChange?.(refreshed.unread_count);
          loadSection();
        });
      });
      return;
    }

    if (activeSection === "profile") {
      content.innerHTML = `
        <div class="split-2 anim-in">
          <div class="card card-pad">
            <h3 style="margin-bottom:14px;">Student Profile</h3>
            <form id="profile-form">
              <div class="form-field mb-3">
                <label>Register Number (Read-only)</label>
                <input class="input" value="${esc(user.register_number || "")}" disabled />
              </div>
              <div class="form-field mb-3">
                <label>College Email (Read-only)</label>
                <input class="input" value="${esc(user.email)}" disabled />
              </div>
              <div class="form-field mb-3">
                <label for="p-name">Full Name</label>
                <input class="input" id="p-name" name="full_name" value="${esc(user.full_name)}" required />
              </div>
              <div class="form-grid mb-3">
                <div class="form-field">
                  <label for="p-dept">Academic Dept</label>
                  <input class="input" id="p-dept" name="academic_dept" value="${esc(user.academic_dept || "")}" required />
                </div>
                <div class="form-field">
                  <label for="p-year">Year of Study</label>
                  <input class="input" id="p-year" name="year_of_study" value="${esc(user.year_of_study || "")}" required />
                </div>
              </div>
              <div class="form-grid mb-4">
                <div class="form-field">
                  <label for="p-phone">Phone</label>
                  <input class="input" id="p-phone" name="phone" value="${esc(user.phone || "")}" />
                </div>
                <div class="form-field">
                  <label for="p-lang">Preferred Language</label>
                  <select class="select" id="p-lang" name="preferred_lang">
                    <option value="en" ${user.preferred_lang === "en" ? "selected" : ""}>English</option>
                    <option value="ta" ${user.preferred_lang === "ta" ? "selected" : ""}>தமிழ் (Tamil)</option>
                  </select>
                </div>
              </div>
              <button class="btn btn-primary" type="submit">${icons.check} Save Profile</button>
            </form>
          </div>

          <div class="card card-pad">
            <h3 style="margin-bottom:14px;">Security &amp; Password</h3>
            <div class="banner banner-info mb-4">${icons.shield}<span>Your session uses an HttpOnly JWT cookie and Argon2id password protection.</span></div>
            <form id="pw-form">
              <div class="form-field mb-3">
                <label for="pw-cur">Current Password</label>
                <input class="input" id="pw-cur" name="current_password" type="password" required />
              </div>
              <div class="form-field mb-4">
                <label for="pw-new">New Password</label>
                <input class="input" id="pw-new" name="new_password" type="password" required placeholder="Min. 8 chars, letters & numbers" />
              </div>
              <button class="btn btn-gold" type="submit">${icons.key} Update Password</button>
            </form>
          </div>
        </div>
      `;

      content.querySelector("#profile-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        try {
          const res = await api.patch("/api/auth/profile", {
            full_name: fd.get("full_name"),
            academic_dept: fd.get("academic_dept"),
            year_of_study: fd.get("year_of_study"),
            phone: fd.get("phone"),
            preferred_lang: fd.get("preferred_lang"),
          });
          setLang(res.user.preferred_lang);
          onUserUpdate(res.user);
          toast("Profile updated.", "success");
        } catch (err) {
          toast(err.message, "error");
        }
      });

      content.querySelector("#pw-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        try {
          await api.post("/api/auth/change-password", {
            current_password: fd.get("current_password"),
            new_password: fd.get("new_password"),
          });
          toast("Password updated successfully.", "success");
          e.target.reset();
        } catch (err) {
          toast(err.message, "error");
        }
      });
    }
  };

  shell();
  loadSection();
}
