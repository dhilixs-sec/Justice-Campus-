/* Justice Campus SPA Bootstrapper with Backend-Verified Route Guards */
import { api, connectNotificationSocket, disconnectNotificationSocket } from "./api.js";
import { onLangChange } from "./i18n.js";
import { renderAdminDashboard } from "./pages/admin.js";
import { renderAuth } from "./pages/auth.js";
import { renderLanding } from "./pages/landing.js";
import { renderStudentDashboard } from "./pages/student.js";
import { toast } from "./ui.js";

const appEl = document.getElementById("app");
let currentUser = null;
let wsOnline = false;
let unreadCount = 0;

function updateLiveIndicators() {
  const dot = document.getElementById("live-dot");
  const lbl = document.getElementById("live-label");
  if (dot) dot.classList.toggle("online", wsOnline);
  if (lbl) lbl.textContent = wsOnline ? "Live Updates On" : "Connecting…";
}

function updateNotifBadges(count) {
  unreadCount = count;
  const sb = document.getElementById("sb-notif-count");
  if (sb) {
    sb.textContent = String(count);
    sb.style.display = count > 0 ? "inline-flex" : "none";
  }
  const tb = document.getElementById("tb-notif-badge");
  if (tb) {
    tb.textContent = String(count);
    tb.style.display = count > 0 ? "grid" : "none";
  }
}

async function verifySession() {
  try {
    const res = await api.get("/api/auth/me");
    currentUser = res.user;
    const notif = await api.get("/api/notifications").catch(() => ({ unread_count: 0 }));
    unreadCount = notif.unread_count || 0;
    connectNotificationSocket({
      onStatus: (online) => {
        wsOnline = online;
        updateLiveIndicators();
      },
      onMessage: (n) => {
        unreadCount += 1;
        updateNotifBadges(unreadCount);
        toast(`${n.title}: ${n.message}`, n.kind === "escalation" ? "error" : "info");
      },
    });
  } catch {
    currentUser = null;
    unreadCount = 0;
    wsOnline = false;
    disconnectNotificationSocket();
  }
  return currentUser;
}

function navigate(path) {
  if (location.pathname !== path) {
    history.pushState(null, "", path);
  }
  route();
}

async function logout() {
  try {
    await api.post("/api/auth/logout", {});
  } catch { /* proceed clearing UI state */ }
  currentUser = null;
  unreadCount = 0;
  wsOnline = false;
  disconnectNotificationSocket();
  toast("Signed out securely.", "info");
  navigate("/");
}

async function route() {
  const path = location.pathname.replace(/\/+$/, "") || "/";

  // Public landing page
  if (path === "/") {
    await verifySession();
    return renderLanding(appEl, { navigate, user: currentUser });
  }

  // Strictly separated auth routes
  if (path === "/student/login" || path === "/login") {
    return renderAuth(appEl, {
      portal: "student",
      mode: "login",
      navigate,
      onAuthenticated: async () => {
        await verifySession();
        navigate("/student");
      },
    });
  }
  if (path === "/student/register" || path === "/register") {
    return renderAuth(appEl, {
      portal: "student",
      mode: "register",
      navigate,
      onAuthenticated: async () => {
        await verifySession();
        navigate("/student");
      },
    });
  }
  if (path === "/admin/login") {
    return renderAuth(appEl, {
      portal: "admin",
      mode: "login",
      navigate,
      onAuthenticated: async () => {
        await verifySession();
        navigate("/admin");
      },
    });
  }

  // Protected Student Dashboard — ALWAYS re-verified against backend /api/auth/me
  if (path === "/student" || path.startsWith("/student/")) {
    const user = await verifySession();
    if (!user) {
      toast("Please sign in to access the Student Dashboard.", "error");
      history.replaceState(null, "", "/student/login");
      return renderAuth(appEl, {
        portal: "student",
        mode: "login",
        navigate,
        onAuthenticated: async () => {
          await verifySession();
          navigate("/student");
        },
      });
    }
    if (user.role !== "student") {
      toast("Redirected to your authorized Admin Dashboard.", "info");
      return navigate("/admin");
    }
    const section = path.split("/")[2] || "overview";
    return renderStudentDashboard(appEl, {
      user,
      section,
      navigate,
      onLogout: logout,
      onUserUpdate: (u) => { currentUser = u; },
      wsOnline,
      unreadCount,
      onNotifChange: updateNotifBadges,
    });
  }

  // Protected Admin Dashboard — ALWAYS re-verified against backend /api/auth/me
  if (path === "/admin" || path.startsWith("/admin/")) {
    const user = await verifySession();
    if (!user) {
      toast("Authorized administrator sign-in required.", "error");
      history.replaceState(null, "", "/admin/login");
      return renderAuth(appEl, {
        portal: "admin",
        mode: "login",
        navigate,
        onAuthenticated: async () => {
          await verifySession();
          navigate("/admin");
        },
      });
    }
    if (user.role !== "admin") {
      toast("Access denied: Admin dashboard is restricted to authorized authorities.", "error");
      return navigate("/student");
    }
    const section = path.split("/")[2] || "overview";
    return renderAdminDashboard(appEl, {
      user,
      section,
      navigate,
      onLogout: logout,
      wsOnline,
      unreadCount,
      onNotifChange: updateNotifBadges,
    });
  }

  // Unknown route -> Landing page
  history.replaceState(null, "", "/");
  await verifySession();
  return renderLanding(appEl, { navigate, user: currentUser });
}

window.addEventListener("popstate", () => route());
onLangChange(() => route());

route();
