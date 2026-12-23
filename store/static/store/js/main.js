document.addEventListener("DOMContentLoaded", () => {
    // Toasts: auto-hide
    document.querySelectorAll(".toast").forEach((t, i) => {
        setTimeout(() => { t.classList.add("hide"); setTimeout(() => t.remove(), 350); }, 3000 + i * 400);
    });

    // Mobile menu
    const toggle = document.getElementById("menu-toggle");
    const nav = document.getElementById("nav-links");
    if (toggle && nav) toggle.addEventListener("click", () => nav.classList.toggle("open"));

    // Broken product images -> neutral placeholder
    const ph = "data:image/svg+xml;utf8," + encodeURIComponent(
        "<svg xmlns='http://www.w3.org/2000/svg' width='400' height='400'><rect width='100%' height='100%' fill='#e2e8f0'/>" +
        "<text x='50%' y='50%' fill='#94a3b8' font-family='sans-serif' font-size='22' text-anchor='middle' dy='.3em'>No image</text></svg>");
    document.querySelectorAll("img").forEach(img => {
        img.addEventListener("error", () => { if (img.src !== ph) img.src = ph; }, { once: true });
    });

    // Auto-submit controls (e.g. the sort dropdown)
    document.querySelectorAll("[data-autosubmit]").forEach(el => {
        el.addEventListener("change", () => { const f = el.form; if (f) f.submit(); });
    });

    // Show / hide password
    document.querySelectorAll(".toggle-pw").forEach(btn => {
        btn.addEventListener("click", () => {
            const input = document.getElementById(btn.dataset.target);
            if (!input) return;
            const show = input.type === "password";
            input.type = show ? "text" : "password";
            btn.textContent = show ? "Hide" : "Show";
        });
    });

    // Password strength meter (signup)
    const pw1 = document.getElementById("id_password1");
    const bar = document.querySelector("#strength span");
    const label = document.getElementById("strength-text");
    if (pw1 && bar) {
        pw1.addEventListener("input", () => {
            const v = pw1.value;
            let score = 0;
            if (v.length >= 8) score++;
            if (/[A-Z]/.test(v) && /[a-z]/.test(v)) score++;
            if (/\d/.test(v)) score++;
            if (/[^A-Za-z0-9]/.test(v)) score++;
            const levels = [["0%", "#dc2626", ""], ["25%", "#dc2626", "Weak"], ["50%", "#d97706", "Fair"], ["75%", "#10b981", "Good"], ["100%", "#059669", "Strong"]];
            const [w, c, t] = levels[v ? score : 0];
            bar.style.width = w; bar.style.background = c;
            if (label) label.textContent = t ? "Password strength: " + t : "";
        });
    }

    // Prevent double submit
    document.querySelectorAll("form").forEach(f => f.addEventListener("submit", () => {
        const b = f.querySelector("button[type=submit]");
        if (b && f.checkValidity()) setTimeout(() => { b.disabled = true; b.textContent = "Please wait..."; }, 0);
    }));
});

// Store panel: poll for new orders so the owner sees them without refreshing
(function () {
    const page = document.querySelector("[data-seller-page]");
    if (!page) return;
    let last = null;
    const badge = document.getElementById("pending-badge");
    const tick = () => fetch(page.dataset.pollUrl, { credentials: "same-origin" })
        .then(r => r.ok ? r.json() : null)
        .then(d => {
            if (!d) return;
            if (badge) { badge.textContent = d.pending; badge.hidden = d.pending === 0; }
            if (last !== null && d.latest_id > last) {
                let box = document.getElementById("toasts");
                if (!box) { box = document.createElement("div"); box.id = "toasts"; box.className = "toasts"; document.body.appendChild(box); }
                const t = document.createElement("div");
                t.className = "toast"; t.textContent = "New order received! Refresh to see it.";
                box.appendChild(t); setTimeout(() => t.remove(), 6000);
            }
            last = d.latest_id;
        }).catch(() => {});
    tick(); setInterval(tick, 30000);
})();
