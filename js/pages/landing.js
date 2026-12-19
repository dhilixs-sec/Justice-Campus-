/* Public Landing Page — JUSTICE CAMPUS */
import { api } from "../api.js";
import { icons } from "../icons.js";
import { bindLangButtons, langToggleHTML, t, tStatus } from "../i18n.js";
import { esc, STAGES, toast } from "../ui.js";

const TEAM = [
  { name: "Oviya K", role: "Team Justice Minds" },
  { name: "Dhilipkumar N B", role: "Team Justice Minds" },
  { name: "Anbu S", role: "Team Justice Minds" },
  { name: "Vaishnavi D", role: "Team Justice Minds" },
];

export async function renderLanding(container, { navigate, user }) {
  let meta = null;
  try {
    meta = await api.get("/api/public/meta");
  } catch {
    meta = {
      aggregates: { total_cases: 0, resolved_cases: 0, resolution_rate_pct: 0, authority_cells: 7, includes_demo_data: false },
    };
  }
  const agg = meta.aggregates;

  const features = [
    { icon: icons.shield, title: "Strict Role-Based Access", desc: "Real Argon2id + JWT authentication isolates student complaints and scopes admin actions strictly to assigned cells." },
    { icon: icons.eyeOff, title: "Policy-Controlled Anonymity", desc: "Optional anonymous reporting protects student identity on sensitive categories while preserving private case tracking." },
    { icon: icons.sparkle, title: "AI-Assisted Categorization", desc: "Private on-server English & Tamil classifier recommends the right category, priority, and authority cell instantly." },
    { icon: icons.clock, title: "5-Stage Live Tracking", desc: "Every grievance receives a unique ID (JC-2026-XXXX) with a verified action timeline from Submitted to Closed." },
    { icon: icons.bell, title: "Real-Time Notifications", desc: "Instant WebSocket updates keep students and authorities informed on status changes, assignments, and escalations." },
    { icon: icons.chart, title: "Analytics & SLA Escalation", desc: "Interactive dashboards track resolution velocity, category trends, and automatically flag overdue complaints." },
  ];

  const steps = [
    { num: "01", title: "Authenticate Securely", desc: "Register or sign in with your verified student account to keep every grievance protected and private." },
    { num: "02", title: "File with AI Guidance", desc: "Describe your issue, attach optional evidence (PNG/JPG/PDF/TXT), and let our assistant suggest the best category." },
    { num: "03", title: "Authority Review & Action", desc: "Your unique ID routes to the appropriate campus committee with SLA deadlines and logged action notes." },
    { num: "04", title: "Track & Download Report", desc: "Follow every stage live, add follow-ups, receive notifications, and download a printable official report." },
  ];

  const portalBtn = user
    ? `<button class="btn btn-gold btn-sm" id="nav-go-dash">${icons.arrowRight}<span class="btn-text-hide">My Dashboard</span></button>`
    : `
      <button class="btn btn-outline-light btn-sm" id="nav-student-login">${icons.user}<span class="btn-text-hide">${esc(t("student_login"))}</span></button>
      <button class="btn btn-gold btn-sm" id="nav-admin-login">${icons.lock}<span class="btn-text-hide">${esc(t("admin_login"))}</span></button>
    `;

  container.innerHTML = `
    <header class="pub-nav">
      <div class="pub-nav-inner">
        <div class="brand-lockup" id="nav-brand">
          <div class="brand-crest">${icons.scales}</div>
          <div>
            <div class="brand-name">${esc(t("brand"))}</div>
            <div class="brand-sub">Team Justice Minds</div>
          </div>
        </div>
        <nav class="pub-links" id="pub-links">
          <a href="#about">${esc(t("nav_about"))}</a>
          <a href="#features">${esc(t("nav_features"))}</a>
          <a href="#how-it-works">${esc(t("nav_how"))}</a>
          <a href="#about-us">${esc(t("nav_team"))}</a>
          <a href="#contact">${esc(t("nav_contact"))}</a>
        </nav>
        <div class="pub-actions">
          ${langToggleHTML(true)}
          ${portalBtn}
          <button class="mobile-nav-btn" id="mobile-nav-btn" aria-label="Toggle menu">${icons.menu}</button>
        </div>
      </div>
    </header>

    <section class="hero">
      <div class="hero-inner">
        <div class="anim-in">
          <div class="hero-eyebrow">${icons.shield} ${esc(t("hero_eyebrow"))}</div>
          <h1>${esc(t("brand").split(" ")[0])} <span>${esc(t("brand").split(" ").slice(1).join(" "))}</span></h1>
          <div class="hero-tagline">“${esc(t("tagline"))}”</div>
          <p class="hero-desc">${esc(t("hero_desc"))}</p>
          <div class="hero-ctas">
            <button class="btn btn-gold btn-lg" id="hero-student-btn">${icons.user} ${esc(t("hero_cta_student"))}</button>
            <button class="btn btn-outline-light btn-lg" id="hero-admin-btn">${icons.lock} ${esc(t("hero_cta_admin"))}</button>
          </div>
          <div class="hero-trust">
            <span>${icons.lock} ${esc(t("hero_trust_1"))}</span>
            <span>${icons.shield} ${esc(t("hero_trust_2"))}</span>
            <span>${icons.eyeOff} ${esc(t("hero_trust_3"))}</span>
          </div>
        </div>

        <aside class="hero-panel anim-in anim-d2" aria-label="Anonymized portal overview">
          <div class="hero-panel-head">
            <h3>Portal Transparency Snapshot</h3>
            ${agg.includes_demo_data ? `<span class="badge badge-demo">Includes Demo</span>` : ""}
          </div>
          <div class="hero-stat-grid">
            <div class="hero-stat">
              <div class="num">${agg.total_cases}</div>
              <div class="lbl">Cases Processed (Aggregate)</div>
            </div>
            <div class="hero-stat">
              <div class="num">${agg.resolution_rate_pct}%</div>
              <div class="lbl">Resolution Rate</div>
            </div>
            <div class="hero-stat">
              <div class="num">${agg.authority_cells}</div>
              <div class="lbl">Dedicated Authority Cells</div>
            </div>
            <div class="hero-stat">
              <div class="num">2</div>
              <div class="lbl">Languages (EN & தமிழ்)</div>
            </div>
          </div>
          <div class="hero-pipeline">
            <div class="hero-pipeline-label">5-Stage Verified Resolution Pipeline</div>
            <div class="stage-strip">
              ${STAGES.map((s, i) => `<span class="stage-pill">${esc(tStatus(s))}</span>${i < STAGES.length - 1 ? '<span class="stage-arrow">›</span>' : ""}`).join("")}
            </div>
          </div>
          <p style="font-size:0.74rem;color:#A9A299;margin-top:16px;line-height:1.45;">
            Privacy notice: Zero personal details, complaint descriptions, or IDs are exposed publicly. Sign in to access protected dashboards.
          </p>
        </aside>
      </div>
    </section>

    <section class="section" id="about">
      <div class="section-inner">
        <div class="section-head">
          <div class="section-kicker">${esc(t("about_kicker"))}</div>
          <h2>${esc(t("about_title"))}</h2>
        </div>
        <div class="split-2">
          <div class="about-card">
            <h3>${esc(t("about_heading"))}</h3>
            <p>${esc(t("about_text"))}</p>
          </div>
          <div class="about-card">
            <h3>${esc(t("mission_heading"))}</h3>
            <p>${esc(t("mission_text"))}</p>
          </div>
        </div>
      </div>
    </section>

    <section class="section section-alt" id="features">
      <div class="section-inner">
        <div class="section-head">
          <div class="section-kicker">${esc(t("features_kicker"))}</div>
          <h2>${esc(t("features_title"))}</h2>
          <p>Built from the ground up with real backend authorization, database integrity, and compassionate user experience.</p>
        </div>
        <div class="features-grid">
          ${features.map((f) => `
            <div class="feature-card">
              <div class="feature-icon">${f.icon}</div>
              <h3>${esc(f.title)}</h3>
              <p>${esc(f.desc)}</p>
            </div>
          `).join("")}
        </div>
      </div>
    </section>

    <section class="section section-dark" id="how-it-works">
      <div class="section-inner">
        <div class="section-head">
          <div class="section-kicker">${esc(t("how_kicker"))}</div>
          <h2>${esc(t("how_title"))}</h2>
          <p>Every step is timestamped, auditable, and visible only to authorized participants.</p>
        </div>
        <div class="steps-grid">
          ${steps.map((st) => `
            <div class="step-card">
              <div class="step-num">${st.num}</div>
              <h3>${esc(st.title)}</h3>
              <p>${esc(st.desc)}</p>
            </div>
          `).join("")}
        </div>
      </div>
    </section>

    <section class="section" id="about-us">
      <div class="section-inner">
        <div class="section-head">
          <div class="section-kicker">${esc(t("team_kicker"))}</div>
          <h2>${esc(t("team_title"))}</h2>
          <p>${esc(t("team_subtitle"))}</p>
        </div>
        <div class="team-grid">
          ${TEAM.map((m) => {
            const init = m.name.split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase();
            return `
              <div class="team-card">
                <div class="team-avatar">${esc(init)}</div>
                <h4>${esc(m.name)}</h4>
                <div class="team-role">${esc(m.role)}</div>
              </div>
            `;
          }).join("")}
        </div>
      </div>
    </section>

    <section class="section section-alt" id="contact">
      <div class="section-inner">
        <div class="section-head">
          <div class="section-kicker">${esc(t("contact_kicker"))}</div>
          <h2>${esc(t("contact_title"))}</h2>
          <p>Need guidance on portal policies or technical assistance? Reach out to our campus help desk.</p>
        </div>
        <div class="contact-grid">
          <div class="contact-info-card">
            <h3>Justice Campus Help Desk</h3>
            <p style="color:#CFC9C0;font-size:0.9rem;line-height:1.6;">
              Please use this form for general inquiries only. To file a confidential grievance, sign in to the protected Student Portal.
            </p>
            <div class="contact-item">
              ${icons.mail}
              <div><div class="lbl">Email</div><div class="val">helpdesk@justicecampus.edu</div></div>
            </div>
            <div class="contact-item">
              ${icons.phone}
              <div><div class="lbl">Campus Helpline</div><div class="val">+91 44 2400 1800 (Mon–Fri, 9 AM–5 PM)</div></div>
            </div>
            <div class="contact-item">
              ${icons.mapPin}
              <div><div class="lbl">Office</div><div class="val">Student Welfare & Grievance Cell, Administrative Block</div></div>
            </div>
          </div>

          <form class="card card-pad" id="contact-form">
            <div class="form-grid">
              <div class="form-field">
                <label for="c-name">Full Name</label>
                <input class="input" id="c-name" name="name" required minlength="2" placeholder="Your name" />
              </div>
              <div class="form-field">
                <label for="c-email">Email Address</label>
                <input class="input" id="c-email" name="email" type="email" required placeholder="you@college.edu" />
              </div>
              <div class="form-field full">
                <label for="c-subject">Subject</label>
                <input class="input" id="c-subject" name="subject" required minlength="3" placeholder="How can we help?" />
              </div>
              <div class="form-field full">
                <label for="c-message">Message</label>
                <textarea class="textarea" id="c-message" name="message" required minlength="10" placeholder="Write your non-confidential inquiry…"></textarea>
              </div>
              <div class="form-field full">
                <button class="btn btn-primary btn-lg" type="submit" id="c-submit">${icons.mail} Send Inquiry</button>
              </div>
            </div>
          </form>
        </div>
      </div>
    </section>

    <footer class="pub-footer">
      <div class="pub-footer-inner">
        <span><strong style="color:#E5D4B3;">JUSTICE CAMPUS</strong> — ${esc(t("tagline"))}</span>
        <span>Built by <strong style="color:#FCFBF8;">Team Justice Minds</strong> • Oviya K · Dhilipkumar N B · Anbu S · Vaishnavi D</span>
      </div>
    </footer>
  `;

  bindLangButtons(container);
  container.querySelector("#nav-brand")?.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
  container.querySelector("#mobile-nav-btn")?.addEventListener("click", () => {
    container.querySelector("#pub-links")?.classList.toggle("open");
  });
  container.querySelectorAll("#pub-links a").forEach((a) => {
    a.addEventListener("click", () => container.querySelector("#pub-links")?.classList.remove("open"));
  });

  if (user) {
    container.querySelector("#nav-go-dash")?.addEventListener("click", () => {
      navigate(user.role === "admin" ? "/admin" : "/student");
    });
  }
  const goStudent = () => navigate(user?.role === "student" ? "/student" : "/student/login");
  const goAdmin = () => navigate(user?.role === "admin" ? "/admin" : "/admin/login");
  container.querySelector("#nav-student-login")?.addEventListener("click", goStudent);
  container.querySelector("#nav-admin-login")?.addEventListener("click", goAdmin);
  container.querySelector("#hero-student-btn")?.addEventListener("click", goStudent);
  container.querySelector("#hero-admin-btn")?.addEventListener("click", goAdmin);

  container.querySelector("#contact-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = container.querySelector("#c-submit");
    btn.disabled = true;
    const fd = new FormData(e.target);
    try {
      const res = await api.post("/api/public/contact", {
        name: fd.get("name"),
        email: fd.get("email"),
        subject: fd.get("subject"),
        message: fd.get("message"),
      });
      toast(res.message, "success");
      e.target.reset();
    } catch (err) {
      toast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });
}
