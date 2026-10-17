/** All styles for the public album page (kept tiny and framework-free). */
export const VIEWER_CSS = `
html,body{margin:0;background:#fff;color:#1c1917;font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}
.sv-msg{min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:24px;text-align:center}
.sv-msg h1{font-size:22px;margin:0 0 8px}
.sv-msg p{color:#78716c;margin:0}

.sv-lock{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;background:#fafaf9}
.sv-lock-card{width:100%;max-width:360px;background:#fff;border:1px solid #e7e5e4;border-radius:16px;padding:28px;box-shadow:0 10px 30px rgb(0 0 0 / .06);display:flex;flex-direction:column}
.sv-lock-icon{width:44px;height:44px;border-radius:12px;background:#f5f3ff;color:#6d28d9;display:flex;align-items:center;justify-content:center;margin-bottom:16px}
.sv-lock h1{font-size:20px;margin:0;line-height:1.3;overflow-wrap:anywhere}
.sv-lock-by{color:#78716c;font-size:14px;margin:4px 0 20px}
.sv-lock label{font-size:14px;font-weight:500;margin-bottom:6px}
.sv-lock input{font:inherit;font-size:16px;padding:10px 12px;border:1px solid #d6d3d1;border-radius:10px;outline:none}
.sv-lock input:focus{border-color:#7c3aed;box-shadow:0 0 0 3px rgb(124 58 237 / .15)}
.sv-lock-err{color:#dc2626;font-size:13px;min-height:18px;margin:6px 0 10px}
.sv-lock button{font:inherit;font-weight:600;font-size:15px;padding:11px;border-radius:10px;border:0;background:#1c1917;color:#fff;cursor:pointer}
.sv-lock button:disabled{opacity:.6;cursor:default}

.sv-album{min-height:100vh;display:flex;flex-direction:column}
.sv-album *{box-sizing:border-box}
.sv-hero{position:relative;height:min(68vh,620px);min-height:320px;overflow:hidden;background:#1c1917;color:#fff;display:flex;align-items:flex-end}
.sv-hero-ph,.sv-hero-img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.sv-hero-ph{filter:blur(18px);transform:scale(1.08)}
.sv-hero-img{opacity:0;transition:opacity .5s ease}
.sv-hero-img.sv-loaded{opacity:1}
.sv-hero::after{content:"";position:absolute;inset:0;background:linear-gradient(to top,rgb(0 0 0 / .72),rgb(0 0 0 / .15) 55%,rgb(0 0 0 / 0))}
.sv-hero-text{position:relative;z-index:1;width:100%;max-width:1400px;margin:0 auto;padding:32px 24px}
.sv-head{max-width:1400px;width:100%;margin:0 auto;padding:56px 24px 24px}
.sv-album h1{font-family:Georgia,"Times New Roman",serif;font-weight:700;font-size:clamp(30px,5.5vw,60px);line-height:1.08;margin:0;letter-spacing:-.01em;overflow-wrap:anywhere}
.sv-desc{font-size:clamp(16px,2vw,20px);margin:12px 0 0;max-width:720px;opacity:.92;white-space:pre-line}
.sv-meta{font-size:14px;margin:14px 0 0;opacity:.75}
.sv-head .sv-meta{color:#78716c;opacity:1}

.sv-grid{width:100%;max-width:1400px;margin:0 auto;padding:20px 20px 8px;display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px}
.sv-tile{position:relative;aspect-ratio:1;padding:0;border:0;margin:0;background:#e7e5e4;cursor:zoom-in;overflow:hidden;border-radius:10px;display:block;width:100%;
  transform:perspective(900px) rotateX(var(--rx,0deg)) rotateY(var(--ry,0deg)) translateY(var(--lift,0));
  box-shadow:0 1px 2px rgb(28 25 23 / .06),0 6px 16px -6px rgb(28 25 23 / .18);
  transition:transform .35s cubic-bezier(.2,.8,.2,1),box-shadow .35s ease;will-change:transform}
.sv-tile::after{content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;opacity:0;transition:opacity .35s ease;
  background:radial-gradient(circle at var(--gx,50%) var(--gy,0%),rgb(255 255 255 / .28),rgb(255 255 255 / 0) 55%);
  box-shadow:inset 0 0 0 1px rgb(255 255 255 / .12)}
.sv-tile:hover{--lift:-6px;box-shadow:0 2px 4px rgb(28 25 23 / .06),0 22px 44px -12px rgb(28 25 23 / .42);transition-duration:.15s,.35s}
.sv-tile:hover::after{opacity:1}
.sv-tile img,.sv-tile video{width:100%;height:100%;object-fit:cover;display:block;opacity:0;transition:opacity .3s ease}
.sv-tile .sv-loaded{opacity:1}
.sv-tile:focus-visible{outline:3px solid #7c3aed;outline-offset:3px}
.sv-play{position:absolute;right:10px;bottom:10px;width:28px;height:28px;border-radius:999px;background:rgb(0 0 0 / .6);color:#fff;display:flex;align-items:center;justify-content:center;z-index:1}
.sv-more{height:1px}
.sv-empty{text-align:center;color:#78716c;padding:48px 16px}
.sv-foot{margin-top:auto;padding:40px 16px 28px;text-align:center;font-size:13px;color:#a8a29e}
.sv-foot a{color:inherit}

.sv-lb{position:fixed;inset:0;z-index:100;background:#0c0a09}
.sv-lb-stage{position:absolute;inset:56px 0 0;display:flex;align-items:center;justify-content:center;padding:0 8px 16px}
.sv-lb-media{max-width:100%;max-height:100%;object-fit:contain;user-select:none}
.sv-lb-bar{position:absolute;top:0;left:0;right:0;height:56px;display:flex;align-items:center;gap:8px;padding:0 12px;color:#e7e5e4;z-index:2}
.sv-lb-count{flex:1;font-size:14px;font-variant-numeric:tabular-nums;padding-left:6px}
.sv-lb-dl{display:inline-flex;align-items:center;gap:6px;color:#fff;text-decoration:none;font-size:14px;padding:8px 12px;border-radius:999px;background:rgb(255 255 255 / .12)}
.sv-lb-dl[hidden]{display:none}
.sv-lb-dl:hover{background:rgb(255 255 255 / .22)}
.sv-lb button{background:rgb(255 255 255 / .12);color:#fff;border:0;width:44px;height:44px;border-radius:999px;font-size:28px;line-height:1;cursor:pointer}
.sv-lb button:hover{background:rgb(255 255 255 / .22)}
.sv-lb-prev,.sv-lb-next{position:absolute;top:50%;transform:translateY(-50%);z-index:2}
.sv-lb-prev{left:12px}
.sv-lb-next{right:12px}

@media (max-width:640px){
  .sv-grid{grid-template-columns:1fr;gap:14px;padding:14px 12px 4px}
  .sv-tile{aspect-ratio:var(--ar,1);max-height:85vh;border-radius:14px;transform:none;box-shadow:0 2px 6px rgb(28 25 23 / .08),0 14px 30px -14px rgb(28 25 23 / .35)}
  .sv-tile::after{display:none}
  .sv-hero{height:56vh;min-height:300px}
  .sv-hero-text,.sv-head{padding-left:18px;padding-right:18px}
  .sv-lb-prev,.sv-lb-next{display:none}
  .sv-lb-dl span{display:none}
}

/* Depth on scroll: the cover drifts slower than the page, and photos rise into place.
   Uses scroll-driven animations where the browser supports them; no JavaScript. */
@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    .sv-hero-ph,.sv-hero-img{animation:sv-drift linear both;animation-timeline:scroll(root);animation-range:0 100vh}
    .sv-hero-img{transition:opacity .5s ease}
    .sv-hero-text{animation:sv-fade linear both;animation-timeline:scroll(root);animation-range:0 70vh}
    .sv-tile{animation:sv-rise linear both;animation-timeline:view();animation-range:entry 0% entry 70%}
  }
}
@keyframes sv-drift{to{translate:0 22%}}
@keyframes sv-fade{to{opacity:.2;translate:0 -24px}}
@keyframes sv-rise{from{opacity:.3;translate:0 36px;scale:.94}to{opacity:1;translate:0 0;scale:1}}
`;
