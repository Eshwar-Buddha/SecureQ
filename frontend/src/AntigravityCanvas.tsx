import { useEffect, useRef } from "react";

type Props = {
  mousePct: { x: number; y: number };
  theme: "dark" | "light";
  reducedMotion?: boolean;
};

type Particle = {
  x: number;
  y: number;
  ox: number;
  oy: number;
  vx: number;
  vy: number;
  r: number;
  hue: string;
};

/**
 * Floating particles that are pushed away from the cursor (“antigravity” field).
 * Full-viewport, pointer-events none so UI stays clickable.
 */
export function AntigravityCanvas({ mousePct, theme, reducedMotion }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const particlesRef = useRef<Particle[]>([]);
  const mouseRef = useRef(mousePct);
  const themeRef = useRef(theme);
  const rafRef = useRef<number>(0);

  mouseRef.current = mousePct;
  themeRef.current = theme;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReduce =
      reducedMotion ?? window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduce) {
      return;
    }

    const countBase = () => {
      const area = window.innerWidth * window.innerHeight;
      // Light mode should feel brighter / denser (cleaner for wallboard demos).
      const divisor = themeRef.current === "light" ? 8000 : 12000;
      const cap = themeRef.current === "light" ? 220 : 175;
      return Math.min(cap, Math.floor(area / divisor));
    };
    const colorsDark = ["rgba(0, 255, 204,", "rgba(176, 38, 255,", "rgba(255, 0, 127,"];
    const colorsLight = ["rgba(0, 85, 255,", "rgba(210, 55, 85,", "rgba(85, 0, 255,"];

    const rebuild = () => {
      const dpr = Math.min(window.devicePixelRatio ?? 1, 2);
      const w = window.innerWidth;
      const h = window.innerHeight;
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      const palette = themeRef.current === "light" ? colorsLight : colorsDark;
      const n = countBase();
      particlesRef.current = [];
      for (let i = 0; i < n; i += 1) {
        const x = Math.random() * w;
        const y = Math.random() * h;
        const pick = palette[Math.floor(Math.random() * palette.length)];
        particlesRef.current.push({
          x,
          y,
          ox: x,
          oy: y,
          vx: (Math.random() - 0.5) * 0.35,
          vy: (Math.random() - 0.5) * 0.35,
          // Slightly larger particles in BOTH modes (light gets more).
          r: themeRef.current === "light"
            ? 1.0 + Math.random() * 2.6
            : 0.75 + Math.random() * 2.0,
          hue: pick,
        });
      }
    };

    rebuild();
    const onResize = () => rebuild();
    window.addEventListener("resize", onResize);

    let mx = (mouseRef.current.x / 100) * window.innerWidth;
    let my = (mouseRef.current.y / 100) * window.innerHeight;

    const tick = () => {
      const w = window.innerWidth;
      const h = window.innerHeight;
      const t = themeRef.current;
      const m = mouseRef.current;

      mx += ((m.x / 100) * w - mx) * 0.12;
      my += ((m.y / 100) * h - my) * 0.12;

      ctx.clearRect(0, 0, w, h);

      const repelR = 240;
      const repelS = t === "light" ? 5600 : 4500;
      const spring = 0.018;
      const damp = 0.91;

      for (const p of particlesRef.current) {
        let fx = 0;
        let fy = 0;

        const dx = p.x - mx;
        const dy = p.y - my;
        const dist = Math.sqrt(dx * dx + dy * dy) + 8;
        if (dist < repelR + 80) {
          const push = repelS / (dist * dist);
          fx += (dx / dist) * push;
          fy += (dy / dist) * push;
        }

        fx += (p.ox - p.x) * spring;
        fy += (p.oy - p.y) * spring;

        fx += (Math.random() - 0.5) * 0.08;
        fy += (Math.random() - 0.5) * 0.08;

        p.vx = (p.vx + fx) * damp;
        p.vy = (p.vy + fy) * damp;
        p.x += p.vx;
        p.y += p.vy;

        const margin = 4;
        if (p.x < margin) p.x = margin;
        if (p.x > w - margin) p.x = w - margin;
        if (p.y < margin) p.y = margin;
        if (p.y > h - margin) p.y = h - margin;

      const alpha = t === "light"
        ? 0.42 + (p.r / 2.8) * 0.28
        : 0.26 + (p.r / 3.0) * 0.34;
        ctx.fillStyle = `${p.hue}${Math.min(0.85, alpha)})`;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fill();
      }

      rafRef.current = requestAnimationFrame(tick);
    };

    rafRef.current = requestAnimationFrame(tick);

    return () => {
      window.removeEventListener("resize", onResize);
      cancelAnimationFrame(rafRef.current);
    };
  }, [reducedMotion, theme]);

  return (
    <canvas
      ref={canvasRef}
      className="antigravity-canvas"
      aria-hidden
    />
  );
}
