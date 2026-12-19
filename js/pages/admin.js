/* Protected Admin Dashboard — JUSTICE CAMPUS */
import { api } from "../api.js";
import { barChartSVG, donutChartSVG, dualBarTrendSVG } from "../charts.js";
import { icons } from "../icons.js";
import { bindLangButtons, langToggleHTML, t, tCat, tStatus } from "../i18n.js";
import {
  CATEGORIES,
  esc,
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

export function renderAdminDashboard(container, { user, section = "overview", navigate, onLogout, wsOnline, unreadCount, onNotifChange }) {
  let activeSection = section || "overview";
  const isSuper = user.admin_scope === "super_admin";
  let authoritiesCache = [];

  const navItems = [
    { id: "overview", icon: icons.home, label: t("dash_overview") },
    { id: "complaints", icon: icons.list, label: t("dash_complaints") },
    { id: "analytics", icon: icons.chart, label: t("dash_analytics") },
    { id: "escalations", icon: icons.flame, label: t("dash_escalations") },
    { id: "authorities", icon: icons.building, label: t("dash_authorities") },
    { id: "notifications", icon: icons.bell, label: t("dash_notifications"), count: unreadCount },
  ];
  if (isSuper) navItems.push({ id: "audit", icon: icons.shield, label: t("dash_audit") });

  const ensureAuthorities = async () => {
    if (!authoritiesCache.length) {
      const res = await api.get("/api/admin/authorities");
      authoritiesCache = res.authorities || [];
    }
    return authoritiesCache;
  };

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
                <div class="brand-sub">Authority Console</div>
              </div>
            </div>
          </div>
          <div class="sidebar-role-chip">
            ${icons.lock} ${isSuper ? "Chief Grievance Officer" : esc(user.department_code || "Department") + " Admin"}
          </div>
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
                <div class="sub">${esc(user.department_name || "All Departments")}</div>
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
              <h2 class="topbar-title">${esc(navItems.find((n) => n.id === activeSection)?.label || "Admin Dashboard")}</h2>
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
    history.replaceState(null, "", `/admin${sec === "overview" ? "" : "/" + sec}`);
    shell();
    loadSection();
  };

  const openManageModal = async (code, onUpdated) => {
    try {
      const [detailRes, depts] = await Promise.all([
        api.get(`/api/complaints/${encodeURIComponent(code)}`),
        ensureAuthorities(),
      ]);
      const c = detailRes.complaint;
      const rep = c.reporter || {};

      openModal({
        title: `<span class="code-chip">${esc(c.complaint_code)}</span> ${c.is_demo ? '<span class="badge badge-demo">DEMO</span>' : ""} ${c.is_escalated ? '<span class="badge badge-escalated">Escalated</span>' : ""}`,
        bodyHTML: `
          <h3 style="font-size:1.18rem;margin-bottom:8px;">${esc(c.title)}</h3>
          <div class="flex gap-2 flex-wrap mb-3">
            ${statusBadge(c.status)}
            ${priorityBadge(c.priority)}
            <span class="badge badge-low">${esc(tCat(c.category))}</span>
            ${c.sla?.is_overdue ? `<span class="badge badge-overdue">SLA Overdue (${c.sla.elapsed_hours}h)</span>` : ""}
            ${c.is_anonymous ? `<span class="badge badge-anon">${icons.eyeOff} Anonymous</span>` : ""}
          </div>

          ${stepperHTML(c.status)}

          <div class="info-grid mb-4" style="background:var(--half-white);padding:14px;border-radius:8px;border:1px solid var(--taupe-200);">
            <div class="info-item"><label>Reporter</label><div class="val" id="rep-name">${esc(rep.name || "Protected")}</div></div>
            <div class="info-item"><label>Register / Dept</label><div class="val" id="rep-meta">${esc(rep.register_number || "Protected")} ${rep.academic_dept ? "· " + esc(rep.academic_dept) : ""}</div></div>
            <div class="info-item"><label>Email</label><div class="val" id="rep-email">${esc(rep.email || "Protected")}</div></div>
            <div class="info-item"><label>Assigned Cell</label><div class="val">${esc(c.assigned_authority_name)}</div></div>
          </div>

          ${rep.is_masked && rep.can_unmask ? `
            <div class="banner banner-gold mb-4" id="unmask-area">
              ${icons.eyeOff}
              <div style="flex:1;">
                <strong>Identity Protected (Anonymous Submission)</strong>
                <div style="font-size:0.8rem;margin-top:2px;">As Chief Grievance Officer, you may unmask only with a documented legal/policy justification. Action is permanently audited.</div>
                <div class="flex gap-2 mt-2 flex-wrap">
                  <input class="input" id="unmask-just" style="flex:1;min-width:200px;padding:7px 10px;font-size:0.82rem;" placeholder="Justification (min 10 chars)…" />
                  <button type="button" class="btn btn-primary btn-sm" id="unmask-btn">Audited Unmask</button>
                </div>
              </div>
            </div>
          ` : ""}

          <div class="mb-4">
            <h4 style="font-size:0.95rem;margin-bottom:6px;">Complaint Description</h4>
            <p style="font-size:0.9rem;white-space:pre-line;">${esc(c.description)}</p>
          </div>

          ${c.evidence_files.length ? `
            <div class="mb-4">
              <h4 style="font-size:0.95rem;margin-bottom:6px;">Evidence Attachments</h4>
              <div class="file-list">
                ${c.evidence_files.map((ev) => `
                  <div class="file-chip">
                    <span class="flex items-center gap-2">${icons.paperclip} ${esc(ev.original_filename)}</span>
                    <a class="btn btn-outline btn-sm" href="/api/complaints/${encodeURIComponent(c.complaint_code)}/evidence/${ev.id}" target="_blank" rel="noopener">${icons.download} Download</a>
                  </div>
                `).join("")}
              </div>
            </div>
          ` : ""}

          <div class="card card-pad mb-4" style="background:var(--half-white);">
            <h4 style="font-size:0.96rem;margin-bottom:12px;">Authority Case Actions</h4>
            <form id="admin-status-form" class="mb-4">
              <div class="form-grid">
                <div class="form-field">
                  <label for="a-status">Update Status</label>
                  <select class="select" id="a-status" name="status">
                    ${STAGES.map((st) => `<option value="${esc(st)}" ${st === c.status ? "selected" : ""}>${esc(st)}</option>`).join("")}
                  </select>
                </div>
                <div class="form-field">
                  <label for="a-prio">Priority</label>
                  <select class="select" id="a-prio" name="priority">
                    ${["Low", "Medium", "High", "Critical"].map((p) => `<option value="${p}" ${p === c.priority ? "selected" : ""}>${p}</option>`).join("")}
                  </select>
                </div>
                <div class="form-field full">
                  <label for="a-title">Action Taken Title</label>
                  <input class="input" id="a-title" name="action_title" placeholder="e.g., Site inspection completed / Notice issued" />
                </div>
                <div class="form-field full">
                  <label for="a-note">Timeline Remarks / Resolution Note</label>
                  <textarea class="textarea" id="a-note" name="note" style="min-height:78px;" placeholder="Describe the action taken or resolution details…"></textarea>
                </div>
                <div class="form-field full">
                  <label class="checkbox-row" style="padding:8px 12px;">
                    <input type="checkbox" id="a-internal" />
                    <span style="font-size:0.82rem;">Internal authority note (hidden from student timeline)</span>
                  </label>
                </div>
                <div class="form-field full flex gap-2 flex-wrap">
                  <button class="btn btn-primary btn-sm" type="submit">${icons.check} Save Status &amp; Action</button>
                </div>
              </div>
            </form>

            ${isSuper ? `
              <form id="admin-assign-form" class="flex gap-2 flex-wrap" style="padding-top:12px;border-top:1px solid var(--taupe-200);">
                <select class="select" id="a-dept" style="flex:1;min-width:200px;">
                  ${depts.map((d) => `<option value="${d.id}" ${d.id === c.assigned_authority_id ? "selected" : ""}>${esc(d.name)}</option>`).join("")}
                </select>
                <button class="btn btn-outline btn-sm" type="submit">${icons.building} Reassign Authority</button>
              </form>
            ` : ""}

            ${c.status !== "Resolved" && c.status !== "Closed" ? `
              <form id="admin-escalate-form" class="flex gap-2 flex-wrap" style="padding-top:12px;margin-top:12px;border-top:1px solid var(--taupe-200);">
                <input class="input" id="a-esc-reason" style="flex:1;min-width:200px;" placeholder="Reason for escalation (min 5 chars)…" required minlength="5" />
                <button class="btn btn-danger btn-sm" type="submit">${icons.flame} Escalate Case</button>
              </form>
            ` : ""}
          </div>

          <div>
            <h4 style="font-size:0.95rem;margin-bottom:12px;">Full Action Timeline</h4>
            ${timelineHTML(c.timeline)}
          </div>
        `,
        footerHTML: `
          <a class="btn btn-outline" href="/api/complaints/${encodeURIComponent(c.complaint_code)}/report" target="_blank" rel="noopener">${icons.printer} Official Report</a>
          <button class="btn btn-primary" id="modal-done">Close</button>
        `,
        onMount: (panel, close) => {
          panel.querySelector("#modal-done")?.addEventListener("click", close);

          panel.querySelector("#unmask-btn")?.addEventListener("click", async () => {
            const justification = panel.querySelector("#unmask-just").value.trim();
            if (justification.length < 10) {
              toast("Please enter a justification (minimum 10 characters).", "error");
              return;
            }
            try {
              const res = await api.post(`/api/admin/complaints/${encodeURIComponent(c.complaint_code)}/unmask`, { justification });
              panel.querySelector("#rep-name").textContent = res.reporter.name;
              panel.querySelector("#rep-meta").textContent = `${res.reporter.register_number} · ${res.reporter.academic_dept}`;
              panel.querySelector("#rep-email").textContent = res.reporter.email;
              panel.querySelector("#unmask-area").outerHTML = `<div class="banner banner-danger mb-4">${icons.shield}<span>${esc(res.notice)}</span></div>`;
              toast("Identity unmasked and recorded in audit log.", "info");
            } catch (err) {
              toast(err.message, "error");
            }
          });

          panel.querySelector("#admin-status-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            const status = panel.querySelector("#a-status").value;
            const priority = panel.querySelector("#a-prio").value;
            const action_title = panel.querySelector("#a-title").value.trim();
            const note = panel.querySelector("#a-note").value.trim();
            const is_internal = panel.querySelector("#a-internal").checked;
            try {
              await api.patch(`/api/admin/complaints/${encodeURIComponent(c.complaint_code)}/status`, {
                status,
                priority,
                action_title,
                note,
                resolution_notes: status === "Resolved" || status === "Closed" ? note : null,
                is_internal,
              });
              toast(`Updated ${c.complaint_code} to ${status}.`, "success");
              await openManageModal(c.complaint_code, onUpdated);
              onUpdated?.();
            } catch (err) {
              toast(err.message, "error");
            }
          });

          panel.querySelector("#admin-assign-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            const authority_id = Number(panel.querySelector("#a-dept").value);
            try {
              await api.post(`/api/admin/complaints/${encodeURIComponent(c.complaint_code)}/assign`, { authority_id });
              toast("Authority assignment updated.", "success");
              await openManageModal(c.complaint_code, onUpdated);
              onUpdated?.();
            } catch (err) {
              toast(err.message, "error");
            }
          });

          panel.querySelector("#admin-escalate-form")?.addEventListener("submit", async (e) => {
            e.preventDefault();
            const reason = panel.querySelector("#a-esc-reason").value.trim();
            try {
              await api.post(`/api/admin/complaints/${encodeURIComponent(c.complaint_code)}/escalate`, { reason });
              toast(`Complaint ${c.complaint_code} escalated.`, "info");
              await openManageModal(c.complaint_code, onUpdated);
              onUpdated?.();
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

  const renderAdminTable = (rows, onRefresh) => {
    if (!rows.length) {
      return `<div class="empty-state">${icons.clipboard}<h4>No matching complaints</h4><p>Adjust your filters or wait for new student submissions.</p></div>`;
    }
    return `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Complaint ID</th>
              <th>Grievance &amp; Reporter</th>
              <th>Category</th>
              <th>Priority</th>
              <th>Status</th>
              <th>Authority</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${rows.map((c) => `
              <tr>
                <td>
                  <span class="code-chip">${esc(c.complaint_code)}</span>
                  ${c.is_demo ? `<div class="mt-2"><span class="badge badge-demo">DEMO</span></div>` : ""}
                </td>
                <td>
                  <div class="cell-title">${esc(c.title)}</div>
                  <div class="cell-sub">
                    ${c.is_anonymous ? "Anonymous Reporter" : esc(c.reporter?.name || "Student")}
                    ${c.is_escalated ? ` · <span style="color:var(--danger-fg);font-weight:700;">Escalated</span>` : ""}
                    ${c.sla?.is_overdue ? ` · <span class="badge badge-overdue">Overdue ${c.sla.elapsed_hours}h</span>` : ""}
                  </div>
                </td>
                <td>${esc(tCat(c.category))}</td>
                <td>${priorityBadge(c.priority)}</td>
                <td>${statusBadge(c.status)}</td>
                <td class="muted" style="font-size:0.8rem;max-width:170px;">${esc(c.assigned_authority_name)}</td>
                <td style="text-align:right;white-space:nowrap;">
                  <button class="btn btn-primary btn-sm" data-manage="${esc(c.complaint_code)}">Manage</button>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  };

  const bindManageButtons = (el, onRefresh) => {
    el.querySelectorAll("[data-manage]").forEach((b) => {
      b.addEventListener("click", () => openManageModal(b.dataset.manage, onRefresh));
    });
  };

  const loadSection = async () => {
    const content = container.querySelector("#dash-content");
    if (!content) return;

    if (activeSection === "overview") {
      const [analytics, listRes] = await Promise.all([
        api.get("/api/admin/analytics"),
        api.get("/api/admin/complaints"),
      ]);
      const s = analytics.summary;

      content.innerHTML = `
        <div class="flex items-center justify-between flex-wrap gap-3 mb-4">
          <div>
            <h1 style="font-size:1.6rem;">Grievance Command Center</h1>
            <p class="muted" style="font-size:0.9rem;">
              Scope: <strong>${isSuper ? "All Campus Departments (Super Admin)" : esc(user.department_name)}</strong>
              · Real cases: ${s.real_count} · Demo cases: ${s.demo_count}
            </p>
          </div>
          <div class="flex gap-2 flex-wrap">
            <a class="btn btn-outline btn-sm" href="/api/admin/export/csv">${icons.download} Export CSV</a>
            <button class="btn btn-gold btn-sm" id="ov-sla-btn">${icons.flame} Check SLA Delays</button>
          </div>
        </div>

        ${s.demo_count > 0 ? `<div class="banner banner-gold mb-4">${icons.info}<span>Entries tagged <strong>DEMO</strong> are sample records clearly separated from real student submissions. Use the source filter in All Complaints to inspect real vs demo cases.</span></div>` : ""}

        <div class="kpi-grid">
          <div class="kpi-card accent-charcoal anim-in"><div class="kpi-label">Total Complaints</div><div class="kpi-value">${s.total}</div><div class="kpi-sub">${s.resolution_rate_pct}% resolved overall</div></div>
          <div class="kpi-card accent-gold anim-in anim-d1"><div class="kpi-label">Pending / Open</div><div class="kpi-value">${s.pending}</div><div class="kpi-sub">Awaiting completion</div></div>
          <div class="kpi-card accent-sage anim-in anim-d2"><div class="kpi-label">Resolved &amp; Closed</div><div class="kpi-value">${s.resolved}</div><div class="kpi-sub">Avg ${s.avg_resolution_hours || "—"}h resolution</div></div>
          <div class="kpi-card accent-danger anim-in anim-d3"><div class="kpi-label">Escalated / Overdue</div><div class="kpi-value">${s.escalated} <span style="font-size:1rem;color:var(--taupe-500);">/ ${s.overdue}</span></div><div class="kpi-sub">Immediate attention needed</div></div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3>Priority Queue</h3>
            <button class="btn btn-ghost btn-sm" id="ov-all-btn">View All Complaints ${icons.arrowRight}</button>
          </div>
          ${renderAdminTable(listRes.complaints.slice(0, 7), loadSection)}
        </div>
      `;
      bindManageButtons(content, loadSection);
      content.querySelector("#ov-all-btn")?.addEventListener("click", () => switchSection("complaints"));
      content.querySelector("#ov-sla-btn")?.addEventListener("click", async () => {
        const res = await api.post("/api/admin/escalations/run-check", {});
        toast(res.message, res.newly_escalated.length ? "info" : "success");
        loadSection();
      });
      return;
    }

    if (activeSection === "complaints") {
      const fetchTable = async () => {
        const qs = new URLSearchParams();
        const q = content.querySelector("#f-q")?.value.trim();
        const cat = content.querySelector("#f-cat")?.value;
        const st = content.querySelector("#f-status")?.value;
        const pr = content.querySelector("#f-prio")?.value;
        const src = content.querySelector("#f-src")?.value;
        if (q) qs.set("q", q);
        if (cat) qs.set("category", cat);
        if (st) qs.set("status", st);
        if (pr) qs.set("priority", pr);
        if (src) qs.set("source", src);
        const { complaints } = await api.get(`/api/admin/complaints${qs.toString() ? "?" + qs : ""}`);
        const host = content.querySelector("#adm-table-host");
        if (host) {
          host.innerHTML = renderAdminTable(complaints, fetchTable);
          bindManageButtons(host, fetchTable);
        }
      };

      content.innerHTML = `
        <div class="card anim-in">
          <div class="card-header">
            <h3>Manage Student Complaints</h3>
            <a class="btn btn-outline btn-sm" href="/api/admin/export/csv">${icons.download} Export CSV</a>
          </div>
          <div class="table-toolbar">
            <input class="input search-box" id="f-q" placeholder="Search Complaint ID, title, or location…" />
            <select class="select" id="f-cat" style="width:auto;">
              <option value="">All Categories</option>
              ${CATEGORIES.map((c) => `<option value="${esc(c)}">${esc(tCat(c))}</option>`).join("")}
            </select>
            <select class="select" id="f-status" style="width:auto;">
              <option value="">All Statuses</option>
              <option value="Pending">All Pending</option>
              <option value="Completed">All Resolved/Closed</option>
              ${STAGES.map((s) => `<option value="${esc(s)}">${esc(tStatus(s))}</option>`).join("")}
            </select>
            <select class="select" id="f-prio" style="width:auto;">
              <option value="">All Priorities</option>
              ${["Critical", "High", "Medium", "Low"].map((p) => `<option value="${p}">${p}</option>`).join("")}
            </select>
            <select class="select" id="f-src" style="width:auto;">
              <option value="">Real &amp; Demo</option>
              <option value="real">Real Only</option>
              <option value="demo">Demo Only</option>
            </select>
          </div>
          <div id="adm-table-host"><p class="muted" style="padding:20px;">Loading…</p></div>
        </div>
      `;
      ["#f-q", "#f-cat", "#f-status", "#f-prio", "#f-src"].forEach((sel) => {
        content.querySelector(sel)?.addEventListener(sel === "#f-q" ? "input" : "change", fetchTable);
      });
      await fetchTable();
      return;
    }

    if (activeSection === "analytics") {
      const a = await api.get("/api/admin/analytics");
      const statusColors = {
        Submitted: "#8C7E72",
        "Under Review": "#B8975A",
        "In Progress": "#3B556B",
        Resolved: "#3F6B52",
        Closed: "#1F2124",
      };
      content.innerHTML = `
        <div class="kpi-grid anim-in">
          <div class="kpi-card accent-charcoal"><div class="kpi-label">Resolution Rate</div><div class="kpi-value">${a.summary.resolution_rate_pct}%</div><div class="kpi-sub">${a.summary.resolved} of ${a.summary.total} resolved</div></div>
          <div class="kpi-card accent-gold"><div class="kpi-label">Avg Resolution Time</div><div class="kpi-value">${a.summary.avg_resolution_hours}h</div><div class="kpi-sub">Submission to resolution</div></div>
          <div class="kpi-card accent-sage"><div class="kpi-label">Real Submissions</div><div class="kpi-value">${a.summary.real_count}</div><div class="kpi-sub">Excludes ${a.summary.demo_count} demo rows</div></div>
          <div class="kpi-card accent-danger"><div class="kpi-label">Overdue Cases</div><div class="kpi-value">${a.summary.overdue}</div><div class="kpi-sub">Beyond SLA window</div></div>
        </div>

        <div class="charts-grid anim-in anim-d1">
          <div class="chart-card">
            <h3>Complaints by Status</h3>
            ${donutChartSVG(Object.entries(a.by_status).map(([k, v]) => ({ label: k, value: v, color: statusColors[k] })))}
          </div>
          <div class="chart-card">
            <h3>Complaints by Category</h3>
            ${barChartSVG(Object.entries(a.by_category).map(([k, v]) => ({ label: k.replace(" Issues", ""), value: v })))}
          </div>
          <div class="chart-card">
            <h3>Monthly Trend (Filed vs Resolved)</h3>
            ${dualBarTrendSVG(a.monthly_trend)}
          </div>
          <div class="chart-card">
            <h3>Priority Distribution</h3>
            ${barChartSVG(Object.entries(a.by_priority).map(([k, v]) => ({ label: k, value: v, color: k === "Critical" ? "#963B3B" : k === "High" ? "#9A7B43" : k === "Medium" ? "#B8975A" : "#8C7E72" })))}
          </div>
        </div>

        <div class="card card-pad">
          <h3 style="margin-bottom:12px;">Caseload by Authority Cell</h3>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Authority Committee</th><th>Assigned Cases</th></tr></thead>
              <tbody>
                ${a.by_authority.map((d) => `<tr><td><strong>${esc(d.name)}</strong></td><td>${d.count}</td></tr>`).join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;
      return;
    }

    if (activeSection === "escalations") {
      const [escRes, ovRes] = await Promise.all([
        api.get("/api/admin/complaints?escalated_only=true"),
        api.get("/api/admin/complaints?overdue_only=true"),
      ]);
      content.innerHTML = `
        <div class="flex items-center justify-between flex-wrap gap-3 mb-4">
          <div>
            <h1 style="font-size:1.5rem;">Escalations &amp; SLA Monitoring</h1>
            <p class="muted" style="font-size:0.88rem;">Thresholds: Submitted (48h) · Under Review (72h) · In Progress (7 days)</p>
          </div>
          <button class="btn btn-gold" id="run-sla-btn">${icons.flame} Run Escalation Reminder Check</button>
        </div>
        <div class="card mb-4">
          <div class="card-header"><h3>Escalated Complaints (${escRes.complaints.length})</h3></div>
          ${renderAdminTable(escRes.complaints, loadSection)}
        </div>
        <div class="card">
          <div class="card-header"><h3>Overdue / SLA Breach Watchlist (${ovRes.complaints.length})</h3></div>
          ${renderAdminTable(ovRes.complaints, loadSection)}
        </div>
      `;
      bindManageButtons(content, loadSection);
      content.querySelector("#run-sla-btn")?.addEventListener("click", async () => {
        const res = await api.post("/api/admin/escalations/run-check", {});
        toast(res.message, res.newly_escalated.length ? "info" : "success");
        loadSection();
      });
      return;
    }

    if (activeSection === "authorities") {
      const depts = await ensureAuthorities();
      content.innerHTML = `
        <div class="features-grid anim-in">
          ${depts.map((d) => `
            <div class="feature-card">
              <div class="flex items-center justify-between mb-3">
                <div class="feature-icon" style="margin-bottom:0;">${icons.building}</div>
                <span class="badge badge-medium">${d.active_cases} Active</span>
              </div>
              <h3>${esc(d.name)}</h3>
              <p class="mb-3">${esc(d.description)}</p>
              <div class="flex gap-2 flex-wrap mb-2">
                ${d.handles_categories.map((c) => `<span class="badge badge-low">${esc(tCat(c))}</span>`).join("")}
              </div>
              <div class="muted" style="font-size:0.78rem;">${esc(d.email)}</div>
            </div>
          `).join("")}
        </div>
      `;
      return;
    }

    if (activeSection === "notifications") {
      const data = await api.get("/api/notifications");
      onNotifChange?.(data.unread_count);
      content.innerHTML = `
        <div class="card anim-in">
          <div class="card-header">
            <h3>Authority Notifications</h3>
            ${data.unread_count > 0 ? `<button class="btn btn-outline btn-sm" id="mark-all-read">${icons.check} Mark All Read</button>` : ""}
          </div>
          ${data.notifications.length ? data.notifications.map((n) => `
            <div class="notif-item ${n.is_read ? "" : "unread"}">
              <div>
                <div class="notif-title">${esc(n.title)}</div>
                <div class="notif-msg">${esc(n.message)}</div>
                <div class="notif-time">${esc(fmtDate(n.created_at, true))}</div>
              </div>
              ${n.complaint_code ? `<button class="btn btn-primary btn-sm" data-manage="${esc(n.complaint_code)}">Open</button>` : ""}
            </div>
          `).join("") : `<div class="empty-state">${icons.bell}<h4>No notifications yet</h4></div>`}
        </div>
      `;
      bindManageButtons(content, loadSection);
      content.querySelector("#mark-all-read")?.addEventListener("click", async () => {
        await api.post("/api/notifications/read-all", {});
        onNotifChange?.(0);
        loadSection();
      });
      return;
    }

    if (activeSection === "audit" && isSuper) {
      const { logs } = await api.get("/api/admin/audit-logs?limit=80");
      content.innerHTML = `
        <div class="card anim-in">
          <div class="card-header">
            <div>
              <h3>Security &amp; Governance Audit Log</h3>
              <p class="muted" style="font-size:0.8rem;margin-top:2px;">Immutable log of logins, registrations, status updates, escalations, and anonymous unmask events.</p>
            </div>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Time (UTC)</th><th>Action</th><th>Actor</th><th>Target</th><th>Details</th></tr></thead>
              <tbody>
                ${logs.map((l) => `
                  <tr>
                    <td class="muted" style="white-space:nowrap;font-size:0.78rem;">${esc(fmtDate(l.created_at, true))}</td>
                    <td><span class="badge ${l.action.includes("UNMASK") || l.action.includes("FAIL") ? "badge-critical" : "badge-low"}">${esc(l.action)}</span></td>
                    <td style="font-size:0.82rem;"><strong>${esc(l.actor_email)}</strong><div class="cell-sub">${esc(l.actor_role)} · ${esc(l.ip_address)}</div></td>
                    <td class="mono" style="font-size:0.78rem;">${esc(l.target_id)}</td>
                    <td style="font-size:0.82rem;max-width:260px;">${esc(l.details)}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;
    }
  };

  shell();
  loadSection();
}
