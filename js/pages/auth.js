/* Strictly separated Student (Login/Register) & Admin (Login-only) authentication views */
import { api } from "../api.js";
import { icons } from "../icons.js";
import { bindLangButtons, langToggleHTML, t } from "../i18n.js";
import { esc, toast } from "../ui.js";

export function renderAuth(container, { portal, mode = "login", navigate, onAuthenticated }) {
  const isAdmin = portal === "admin";
  let currentMode = isAdmin ? "login" : mode;

  const paint = () => {
    container.innerHTML = `
      <div class="auth-shell">
        <aside class="auth-aside">
          <div>
            <div class="brand-lockup" id="auth-home-brand" style="margin-bottom:38px;">
              <div class="brand-crest">${icons.scales}</div>
              <div>
                <div class="brand-name">${esc(t("brand"))}</div>
                <div class="brand-sub">${esc(isAdmin ? "Authority Portal" : "Student Portal")}</div>
              </div>
            </div>
            <h2>${isAdmin ? "Authorized Authority Access" : "Safe & Confidential Student Portal"}</h2>
            <p>
              ${
                isAdmin
                  ? "Sign in with your assigned institutional grievance officer credentials. All case reviews, status changes, and identity access requests are permanently audited."
                  : "Register or sign in to submit grievances, upload supporting evidence, and track every resolution update privately in real time."
              }
            </p>
            <div class="auth-pillars">
              <div class="auth-pillar">${icons.lock}<span>Backend Argon2id hashing &amp; HttpOnly JWT sessions — never frontend-only authentication.</span></div>
              <div class="auth-pillar">${icons.shield}<span>${isAdmin ? "Strict department permission scoping & audit logging." : "Strict student isolation — only you can access your own complaints."}</span></div>
              <div class="auth-pillar">${icons.eyeOff}<span>${isAdmin ? "Anonymous identities remain masked unless legally unmasked by Chief Grievance Officer." : "Optional anonymous reporting where institution policy permits."}</span></div>
            </div>
          </div>
          <div style="margin-top:32px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
            <span style="font-size:0.78rem;color:#A9A299;">Team Justice Minds • ${esc(t("tagline"))}</span>
            ${langToggleHTML(true)}
          </div>
        </aside>

        <main class="auth-main">
          <div class="auth-card anim-in">
            <div class="auth-back" id="auth-back-home">${icons.arrowLeft} Back to Home</div>
            <h1>${isAdmin ? "Admin Sign In" : currentMode === "register" ? "Student Registration" : "Student Sign In"}</h1>
            <p class="muted" style="font-size:0.88rem;">
              ${
                isAdmin
                  ? "Restricted to authorized college grievance authorities."
                  : currentMode === "register"
                  ? "Create your verified student account to file and track grievances."
                  : "Access your private dashboard and complaint tracking timeline."
              }
            </p>

            ${
              !isAdmin
                ? `
                  <div class="auth-tabs" role="tablist">
                    <button type="button" data-mode="login" class="${currentMode === "login" ? "active" : ""}">Sign In</button>
                    <button type="button" data-mode="register" class="${currentMode === "register" ? "active" : ""}">Create Account</button>
                  </div>
                `
                : `<div class="banner banner-gold mt-4 mb-4">${icons.lock}<span>Admin self-registration is disabled. Accounts are provisioned securely by the institution administrator.</span></div>`
            }

            <div id="auth-error" class="banner banner-danger mb-3" style="display:none;"></div>

            ${
              currentMode === "login"
                ? `
                  <form id="login-form" novalidate>
                    <div class="form-field mb-3">
                      <label for="l-email">${isAdmin ? "Authority Email" : "College Email"}</label>
                      <input class="input" id="l-email" name="email" type="email" autocomplete="username" required placeholder="${isAdmin ? "officer@justicecampus.edu" : "you@college.edu"}" />
                    </div>
                    <div class="form-field mb-4">
                      <label for="l-password">Password</label>
                      <input class="input" id="l-password" name="password" type="password" autocomplete="current-password" required placeholder="Enter your password" />
                    </div>
                    <button class="btn ${isAdmin ? "btn-gold" : "btn-primary"} btn-lg btn-block" type="submit" id="login-submit">
                      ${isAdmin ? icons.lock : icons.user} ${isAdmin ? "Sign In to Admin Dashboard" : "Sign In to Student Dashboard"}
                    </button>
                  </form>
                `
                : `
                  <form id="register-form" novalidate>
                    <div class="form-grid">
                      <div class="form-field full">
                        <label for="r-name">Full Name</label>
                        <input class="input" id="r-name" name="full_name" required placeholder="e.g., Kavitha Rajan" />
                      </div>
                      <div class="form-field full">
                        <label for="r-email">College Email</label>
                        <input class="input" id="r-email" name="email" type="email" required placeholder="name@college.edu" />
                      </div>
                      <div class="form-field">
                        <label for="r-reg">Register Number</label>
                        <input class="input" id="r-reg" name="register_number" required placeholder="e.g., 24CSE019" />
                      </div>
                      <div class="form-field">
                        <label for="r-year">Year of Study</label>
                        <select class="select" id="r-year" name="year_of_study" required>
                          <option value="1st Year">1st Year</option>
                          <option value="2nd Year">2nd Year</option>
                          <option value="3rd Year" selected>3rd Year</option>
                          <option value="4th Year">4th Year</option>
                          <option value="PG / Research">PG / Research</option>
                        </select>
                      </div>
                      <div class="form-field">
                        <label for="r-dept">Academic Department</label>
                        <input class="input" id="r-dept" name="academic_dept" required placeholder="e.g., CSE" />
                      </div>
                      <div class="form-field">
                        <label for="r-phone">Phone (Optional)</label>
                        <input class="input" id="r-phone" name="phone" placeholder="10-digit mobile" />
                      </div>
                      <div class="form-field full">
                        <label for="r-password">Password</label>
                        <input class="input" id="r-password" name="password" type="password" required placeholder="Min. 8 chars, letters & numbers" />
                        <span class="hint">Stored securely using Argon2id password hashing.</span>
                      </div>
                      <div class="form-field full">
                        <button class="btn btn-primary btn-lg btn-block" type="submit" id="register-submit">
                          ${icons.shield} Create Student Account
                        </button>
                      </div>
                    </div>
                  </form>
                `
            }

            <div style="margin-top:20px;padding-top:16px;border-top:1px solid var(--taupe-200);text-align:center;font-size:0.84rem;color:var(--taupe-700);">
              ${
                isAdmin
                  ? `Are you a student? <a href="#" id="switch-portal" style="color:var(--gold-700);font-weight:700;">Go to Student Login</a>`
                  : `College authority? <a href="#" id="switch-portal" style="color:var(--gold-700);font-weight:700;">Go to Admin Login</a>`
              }
            </div>
          </div>
        </main>
      </div>
    `;

    bindLangButtons(container);
    container.querySelector("#auth-home-brand")?.addEventListener("click", () => navigate("/"));
    container.querySelector("#auth-back-home")?.addEventListener("click", () => navigate("/"));
    container.querySelector("#switch-portal")?.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(isAdmin ? "/student/login" : "/admin/login");
    });
    container.querySelectorAll(".auth-tabs button").forEach((b) => {
      b.addEventListener("click", () => {
        currentMode = b.dataset.mode;
        paint();
      });
    });

    const showErr = (msg) => {
      const box = container.querySelector("#auth-error");
      if (!box) return;
      box.innerHTML = `${icons.alert}<span>${esc(msg)}</span>`;
      box.style.display = "flex";
    };

    container.querySelector("#login-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = container.querySelector("#login-submit");
      btn.disabled = true;
      const fd = new FormData(e.target);
      try {
        const res = await api.post("/api/auth/login", {
          email: String(fd.get("email") || "").trim(),
          password: String(fd.get("password") || ""),
          expected_role: portal,
        });
        toast(`Welcome back, ${res.user.full_name}`, "success");
        onAuthenticated(res.user);
      } catch (err) {
        showErr(err.message);
      } finally {
        btn.disabled = false;
      }
    });

    container.querySelector("#register-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = container.querySelector("#register-submit");
      btn.disabled = true;
      const fd = new FormData(e.target);
      try {
        const res = await api.post("/api/auth/register", {
          full_name: String(fd.get("full_name") || "").trim(),
          email: String(fd.get("email") || "").trim(),
          register_number: String(fd.get("register_number") || "").trim(),
          year_of_study: String(fd.get("year_of_study") || ""),
          academic_dept: String(fd.get("academic_dept") || "").trim(),
          phone: String(fd.get("phone") || "").trim(),
          password: String(fd.get("password") || ""),
        });
        toast("Student account registered successfully!", "success");
        onAuthenticated(res.user);
      } catch (err) {
        showErr(err.message);
      } finally {
        btn.disabled = false;
      }
    });
  };

  paint();
}
