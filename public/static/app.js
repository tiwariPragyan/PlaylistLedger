const form = document.querySelector("#playlist-form");
const urlField = document.querySelector("#playlist-url");
const button = document.querySelector("#generate-btn");
const errorBox = document.querySelector("#error-box");
const resultCard = document.querySelector("#result-card");
let currentReport = null;

const particleCanvas = document.querySelector(".particle-field");
const particleContext = particleCanvas?.getContext("2d");
if (particleCanvas && particleContext) {
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const pointer = { x: 0, y: 0, active: false };
  let particles = [];
  let frame = 0;
  let width = 0;
  let height = 0;

  function resizeParticles() {
    window.cancelAnimationFrame(frame);
    const bounds = particleCanvas.getBoundingClientRect();
    const pixelRatio = Math.min(window.devicePixelRatio || 1, 1.5);
    width = bounds.width;
    height = bounds.height;
    particleCanvas.width = Math.round(width * pixelRatio);
    particleCanvas.height = Math.round(height * pixelRatio);
    particleContext.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
    pointer.x = width * 0.5;
    pointer.y = height * 0.5;
    pointer.x = width * 0.72;
    pointer.y = height * 0.5;
    const count = Math.min(440, Math.max(120, Math.round((width * height) / 2800)));
    particles = Array.from({ length: count }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      radius: 0.8 + Math.random() * 1.35,
      length: 3 + Math.random() * 5.5,
      speed: 0.025 + Math.random() * 0.09,
      drift: (Math.random() - 0.5) * 0.07,
      phase: Math.random() * Math.PI * 2,
      hue: Math.random(),
      vx: 0,
      vy: 0,
    }));
    renderParticles(0);
  }

  function renderParticles(time) {
    particleContext.clearRect(0, 0, width, height);
    for (const particle of particles) {
      if (!reducedMotion.matches) {
        if (pointer.active) {
          const dx = particle.x - pointer.x;
          const dy = particle.y - pointer.y;
          const distance = Math.max(1, Math.sqrt(dx * dx + dy * dy));
          const radius = 420;
          if (distance < radius) {
            const force = (1 - distance / radius) * 0.22;
            particle.vx += (dx / distance) * force;
            particle.vy += (dy / distance) * force;
          }
        }
        particle.vx *= 0.91;
        particle.vy *= 0.91;
        particle.y -= particle.speed;
        particle.x += particle.drift + Math.sin(time * 0.00025 + particle.phase) * 0.055 + particle.vx;
        particle.y += particle.vy;
        if (particle.y < -8) {
          particle.y = height + 8;
          particle.x = Math.random() * width;
        }
        if (particle.x < -8) particle.x = width + 8;
        if (particle.x > width + 8) particle.x = -8;
      }
      const dx = particle.x - pointer.x;
      const dy = particle.y - pointer.y;
      const distance = Math.sqrt(dx * dx + dy * dy);
      const proximity = pointer.active ? Math.max(0, 1 - distance / 460) : 0;
      const alpha = 0.22 + proximity * 0.78;
      const color = particle.hue > 0.62 ? [91, 118, 255] : [69, 127, 255];

      if (proximity > 0.015) {
        const radialAngle = Math.atan2(dy, dx);
        const velocityAngle = Math.hypot(particle.vx, particle.vy) > 0.12
          ? Math.atan2(particle.vy, particle.vx)
          : radialAngle;
        const angle = velocityAngle + Math.sin(particle.phase) * 0.34;
        const streakLength = particle.length * (0.4 + proximity * 1.05);
        particleContext.strokeStyle = `rgba(${color[0]}, ${color[1]}, ${color[2]}, ${alpha})`;
        particleContext.lineWidth = particle.radius * (0.85 + proximity * 0.8);
        particleContext.lineCap = "round";
        particleContext.beginPath();
        particleContext.moveTo(
          particle.x - Math.cos(angle) * streakLength * 0.5,
          particle.y - Math.sin(angle) * streakLength * 0.5
        );
        particleContext.lineTo(
          particle.x + Math.cos(angle) * streakLength * 0.5,
          particle.y + Math.sin(angle) * streakLength * 0.5
        );
        particleContext.stroke();
      } else {
        particleContext.fillStyle = `rgba(${color[0]}, ${color[1]}, ${color[2]}, 0.2)`;
        particleContext.beginPath();
        particleContext.arc(particle.x, particle.y, particle.radius * 0.7, 0, Math.PI * 2);
        particleContext.fill();
      }
    }

    if (!reducedMotion.matches) frame = window.requestAnimationFrame(renderParticles);
  }

  document.addEventListener("pointermove", (event) => {
    const bounds = particleCanvas.getBoundingClientRect();
    pointer.x = event.clientX - bounds.left;
    pointer.y = event.clientY - bounds.top;
    pointer.active = true;
  }, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => {
    pointer.active = false;
  }, { passive: true });
  window.addEventListener("resize", resizeParticles, { passive: true });
  reducedMotion.addEventListener("change", () => {
    window.cancelAnimationFrame(frame);
    renderParticles(0);
  });
  resizeParticles();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.hidden = true;
  resultCard.hidden = true;
  currentReport = null;
  const url = urlField.value.trim();
  if (!url) {
    showError("Paste a YouTube playlist link to get started.");
    urlField.focus();
    return;
  }
  button.disabled = true;
  button.querySelector(".button-label").textContent = "Adding up runtimes…";
  try {
    const response = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not generate the playlist report.");
    currentReport = data;
    document.querySelector("#result-title").textContent = data.title;
    document.querySelector("#video-count").textContent = data.video_count.toLocaleString();
    document.querySelector("#total-runtime").textContent = data.total_duration;
    const playlistLink = document.querySelector("#playlist-link");
    playlistLink.href = data.url;
    resultCard.hidden = false;
    resultCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (error) {
    const message = error instanceof TypeError
      ? "Can't reach the playlist service. Start the app with Start Playlist Ledger.bat, then open http://127.0.0.1:5050."
      : error.message || "Something went wrong. Please try again.";
    showError(message);
  } finally {
    button.disabled = false;
    button.querySelector(".button-label").textContent = "Make my PDF";
  }
});

document.querySelector("#download-btn").addEventListener("click", () => {
  if (!currentReport) return;
  const bytes = Uint8Array.from(atob(currentReport.pdf_base64), (character) => character.charCodeAt(0));
  const blob = new Blob([bytes], { type: "application/pdf" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `${currentReport.filename}-playlist.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(link.href);
});

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}
