/* The loading page's own markup and stylesheet.
 *
 * The overlay, its card and both of their stylesheets lived in webapp.py's page
 * template, which is a Python string: no formatter, no linter, no check that
 * the rule a comment describes is the rule written. They live here now, beside
 * the module that drives them, and tools/build_boot.py writes them out as
 * web/boot/boot.html and web/boot/boot.css for the page to inline.
 *
 * Both of them are still inlined as markup and CSS rather than injected by the
 * script: the loader has to be in the first frame a phone paints, and an
 * overlay created after the first long frame is exactly the blank screen it
 * exists to cover.
 *
 * The adults' card is the reference composition: one frosted sheet over a warm
 * peach-and-mint wash, the mascot in a lit well inside a green-to-gold ring,
 * a green-into-gold wordmark, the three tiles, and a book rule under the bar.
 * The palette is the app's own ladder; the greens and golds are boot-local
 * tokens declared on .boot and answered again by the dark block, so the card
 * is drawn twice from one set of rules.
 */

export const BOOT_CSS = `
  /* ---- the boot screen ----
     Shown on every cold start, before anything else paints. It is in the
     markup rather than added by script on purpose: the boot reads about a
     megabyte of JSON, and a script-added overlay arrives after the first
     long frame - which is the blank screen it was meant to cover.

     The composition is a lit glass card floating over a warm wash, rather
     than a logo on an empty field. Everything that moves is transform- or
     opacity-only, so the five seconds this is on screen do not compete with
     the JSON reads behind it for the phone's main thread.

     It always goes away. Three ways out, because a loader that cannot be
     dismissed is the one bug worse than no loader at all: the boot finishing,
     a window error, and a deadline that fires whatever happened in between.
  */
  .boot {
    position: fixed; inset: 0; z-index: 9998;
    display: flex;
    overflow: hidden; isolation: isolate;
    padding: max(14px, env(safe-area-inset-top)) 14px
             max(14px, env(safe-area-inset-bottom));
    /* Solid first, gradients second. A background made only of gradients is
       transparent until those gradients rasterise, so the very first frame of
       the cold start showed the page's own field, not this screen's; the
       colour underneath is the gradient's own middle stop, so a late raster
       is invisible rather than a flash of something else. */
    background-color: var(--surf-3);
    background-image:
      radial-gradient(70% 46% at 4% 6%, var(--boot-wash-a) 0%, transparent 68%),
      radial-gradient(72% 50% at 102% 22%, var(--boot-wash-b) 0%, transparent 70%),
      radial-gradient(80% 46% at 46% 106%, var(--boot-wash-c) 0%, transparent 72%),
      linear-gradient(168deg, var(--surf-2) 0%, var(--surf-3) 52%, var(--surf-3) 100%);
    transition: opacity .4s cubic-bezier(.22,1,.36,1), visibility .4s;

    /* ---- the boot's own palette -----------------------------------------
       Peach, mint and gold washes, a glass sheet, a lit well, and the one
       gradient the eye lands on: the wordmark, spring green into gold. These
       are local to the loading page - the app's ladder supplies the field,
       the inks and the lines - and the dark block below answers every one of
       them, so no colour here is written once and hoped to fit both themes. */
    --boot-wash-a: rgba(255, 205, 130, .55);
    --boot-wash-b: rgba(150, 205, 132, .58);
    --boot-wash-c: rgba(255, 196, 84, .42);
    --boot-card-solid: rgba(255, 252, 239, .55);
    --boot-card-1: rgba(255, 253, 244, .62);
    --boot-card-2: rgba(250, 249, 233, .42);
    --boot-card-3: rgba(238, 246, 226, .40);
    --boot-card-line: rgba(255, 255, 255, .85);
    --boot-card-shadow: 0 50px 90px -34px rgba(120, 92, 34, .40),
      0 1px 0 rgba(255, 255, 255, .95) inset;
    --boot-sheen: rgba(255, 255, 255, .30);
    --boot-well: radial-gradient(circle at 34% 24%, #ffffff, #fdf6e4 55%, #f0e7cf 100%);
    --boot-well-shadow: inset 0 0 0 1px rgba(255, 255, 255, .90),
      inset 0 -14px 26px rgba(205, 185, 140, .30),
      0 10px 26px -10px rgba(120, 95, 40, .35);
    --boot-ring: conic-gradient(from 200deg, rgba(126, 180, 74, .95),
      rgba(226, 182, 74, .85) 32%, rgba(255, 255, 255, .95) 56%,
      rgba(120, 175, 72, .90) 78%, rgba(126, 180, 74, .95));
    --boot-name-a: #3f6f1c; --boot-name-b: #62851f;
    --boot-name-c: #a8931c; --boot-name-d: #eeb036;
    --boot-tag-ink: #6d6a56;
    --boot-tile-bg: linear-gradient(170deg, rgba(255, 255, 255, .78),
      rgba(255, 255, 255, .46));
    --boot-tile-line: rgba(255, 255, 255, .85);
    --boot-tile-shadow: 0 8px 18px -12px rgba(120, 95, 40, .55),
      0 1px 0 rgba(255, 255, 255, .90) inset;
    --boot-icon-ink: #3f6f38;
    --boot-tile-ink: #33402a;
    --boot-tile-muted: #6b6c58;
    --boot-track-bg: linear-gradient(180deg, rgba(238, 231, 208, .95),
      rgba(228, 220, 196, .90));
    --boot-track-line: rgba(255, 255, 255, .70);
    --boot-fill: linear-gradient(90deg, #4f8f33 0%, #7db83a 34%,
      #b5c02f 62%, #e3a72c 100%);
    --boot-fill-glow: rgba(150, 190, 60, .45);
    --boot-meta-ink: #6f6c58;
    --boot-pct-ink: #3f6f38;
    --boot-foot-ink: #5b6a45;
  }
  .boot.gone { opacity: 0; visibility: hidden; pointer-events: none; }

  /* The same palette, read against graphite: the washes drop to a fifth of
     their strength, the glass to single-digit white, and the greens and golds
     lift toward the light so the card keeps its shape at 1am. A shadow on a
     dark field shows nothing, so the dark card is held by its edge instead. */
  [data-theme="dark"] .boot {
    --boot-wash-a: rgba(226, 176, 88, .20);
    --boot-wash-b: rgba(126, 196, 96, .22);
    --boot-wash-c: rgba(96, 150, 110, .16);
    --boot-card-solid: rgba(37, 42, 53, .58);
    --boot-card-1: rgba(255, 255, 255, .075);
    --boot-card-2: rgba(255, 255, 255, .028);
    --boot-card-3: rgba(255, 255, 255, .055);
    --boot-card-line: rgba(255, 255, 255, .11);
    --boot-card-shadow: 0 50px 90px -34px rgba(0, 0, 0, .80),
      0 1px 0 rgba(255, 255, 255, .09) inset;
    --boot-sheen: rgba(255, 255, 255, .10);
    --boot-well: radial-gradient(circle at 34% 24%, #3a4030, #262a24 58%, #1b1e1a 100%);
    --boot-well-shadow: inset 0 0 0 1px rgba(255, 255, 255, .10),
      inset 0 -14px 26px rgba(0, 0, 0, .45),
      0 10px 26px -10px rgba(0, 0, 0, .60);
    --boot-ring: conic-gradient(from 200deg, rgba(150, 206, 96, .85),
      rgba(230, 186, 96, .75) 32%, rgba(255, 255, 255, .55) 56%,
      rgba(140, 200, 96, .80) 78%, rgba(150, 206, 96, .85));
    --boot-name-a: #9ed36a; --boot-name-b: #c2d75d;
    --boot-name-c: #e4bc58; --boot-name-d: #f9cf7a;
    --boot-tag-ink: #a9b2c5;
    --boot-tile-bg: linear-gradient(170deg, rgba(255, 255, 255, .075),
      rgba(255, 255, 255, .025));
    --boot-tile-line: rgba(255, 255, 255, .10);
    --boot-tile-shadow: 0 8px 18px -12px rgba(0, 0, 0, .80),
      0 1px 0 rgba(255, 255, 255, .07) inset;
    --boot-icon-ink: #9ad07c;
    --boot-tile-ink: #dfe7d6;
    --boot-tile-muted: #97a08f;
    --boot-track-bg: linear-gradient(180deg, rgba(255, 255, 255, .10),
      rgba(255, 255, 255, .05));
    --boot-track-line: rgba(255, 255, 255, .10);
    --boot-fill: linear-gradient(90deg, #6fae52 0%, #9ccc58 34%,
      #d0c453 62%, #efb45a 100%);
    --boot-fill-glow: rgba(150, 200, 90, .35);
    --boot-meta-ink: #a9b2c5;
    --boot-pct-ink: #a8d884;
    --boot-foot-ink: #8fa07a;
  }

  /* Static color, moving light. No filter on an animated layer: a blur here
     is re-rasterised every frame on the one screen that must stay smooth. */
  .boot-aurora { position: absolute; inset: 0; z-index: -1; pointer-events: none; }
  .boot-aurora i {
    position: absolute; display: block;
    width: 62vmax; height: 62vmax; border-radius: 50%;
    background: radial-gradient(circle, var(--boot-wash-a) 0%, transparent 68%);
    animation: bootDrift 19s ease-in-out infinite alternate;
  }
  .boot-aurora i:nth-child(1) { top: -34vmax; left: -26vmax; }
  .boot-aurora i:nth-child(2) {
    top: 18vmax; right: -34vmax;
    background: radial-gradient(circle, var(--boot-wash-b) 0%, transparent 68%);
    animation-duration: 24s; animation-delay: -7s;
  }
  .boot-aurora i:nth-child(3) {
    bottom: -38vmax; left: 8vmax;
    background: radial-gradient(circle, var(--boot-wash-c) 0%, transparent 70%);
    animation-duration: 29s; animation-delay: -13s;
  }
  /* Four glass bubbles: the small, still objects that make the wash read as a
     room with light in it rather than as a gradient. They are inside the
     aurora wrapper, so the child's band switches them off with it. */
  .boot-bub {
    position: absolute; display: block; border-radius: 50%;
    background: linear-gradient(150deg, var(--glint) 0%, transparent 78%);
    border: 1px solid var(--boot-card-line); opacity: .55;
  }
  .boot-bub-1 { width: 58px; height: 58px; top: 62px; right: 52px; }
  .boot-bub-2 { width: 26px; height: 26px; top: 44px; left: 112px; }
  .boot-bub-3 { width: 70px; height: 70px; top: 320px; left: -22px; opacity: .38; }
  .boot-bub-4 { width: 30px; height: 30px; bottom: 76px; left: 44px; opacity: .42; }
  @keyframes bootDrift {
    0%   { transform: translate3d(-2%, -1%, 0) scale(1); }
    50%  { transform: translate3d(4%, 3%, 0) scale(1.08); }
    100% { transform: translate3d(-1%, 5%, 0) scale(1.03); }
  }

  /* The card is most of the screen on purpose. A loader that is a small badge
     in the middle of a large field reads as a stalled page; one that fills the
     frame, names the section it is on and shows how much is left reads as
     work in progress. It is measured from its own contents, so a phone that
     is shorter than the design turns its padding down (see the media query at
     the end) rather than clipping the foot. */
  .boot-in {
    position: relative; z-index: 1; margin: auto;
    width: min(100%, 420px);
    display: flex; flex-direction: column; align-items: center;
    gap: 16px;
    padding: 40px 24px 22px;
    border-radius: 34px;
    /* The same two-step as the backdrop, for the same reason: the card has to
       be a rounded rect in its first raster, and a gradient alone is not
       opaque until it has been rasterised. The colour under the glass is the
       raised surface; the three gradient stops are what make it glass. */
    background-color: var(--boot-card-solid);
    background-image: linear-gradient(168deg, var(--boot-card-1),
      var(--boot-card-2) 56%, var(--boot-card-3));
    border: 1px solid var(--boot-card-line);
    backdrop-filter: blur(30px) saturate(150%);
    -webkit-backdrop-filter: blur(30px) saturate(150%);
    overflow: hidden;
    /* No entrance animation. It was a .72s rise-and-settle, and it cost the
       first frame the whole card's contents: a transform animation promotes
       the card to its own compositor layer, and on a cold renderer that layer
       rasterises a frame after the backdrop - the phone showed a rounded rect
       with nothing in it, then the fox, the wordmark and a bar at 0%. The
       loading screen is the first thing anyone sees; it arrives complete. */
  }
  /* The card's drop shadow - a 90px blur under a 420px rounded rect - is its
     most expensive paint, and the part of the card the eye reads last. Like
     the sweep below, it is added one frame after the card has painted. */
  html.boot-lit .boot-in {
    box-shadow: var(--boot-card-shadow);
  }
  /* A lit top edge: a sheet picks up the light along its first centimetre, and
     without it the glass reads as a flat tint. */
  .boot-in::before {
    content: ''; position: absolute; inset: 0; border-radius: inherit;
    background: linear-gradient(180deg, var(--boot-sheen) 0%, transparent 26%);
    pointer-events: none;
  }
  /* One slow band of light crosses the card, so the surface is never still
     even while the bar is waiting. Transform only, and behind the content.

     It is created by html.boot-lit, one frame after the card has painted,
     rather than with the markup: a full-card gradient inside an animated
     pseudo-element is rastered into a layer of its own, and on a cold renderer
     that layer lands after the card it crosses. The band is transparent for
     the first 3.5 s of its 6.5 s cycle, so a frame of delay costs the
     animation nothing and saves the first frame a second full-card gradient. */
  .boot-in::after { content: none; }
  html.boot-lit .boot-in::after {
    content: ""; position: absolute; inset: -40% -10%;
    background: linear-gradient(104deg, transparent 38%,
      var(--glint) 50%, transparent 62%);
    transform: translateX(-70%) rotate(0.001deg);
    animation: bootSweep 6.5s ease-in-out infinite;
    pointer-events: none;
  }
  @keyframes bootSweep {
    0%, 55% { transform: translateX(-70%); opacity: 0; }
    70%     { opacity: .9; }
    100%    { transform: translateX(70%); opacity: 0; }
  }
  .boot-in > * { position: relative; z-index: 1; }

  /* The mark: the mascot inside a lit well, with a green-to-gold ring drawn
     round it. The ring is a masked conic ring rather than a border, so it can
     carry the two colours and a white highlight in one stroke; it turns very
     slowly, which is the only motion on the card that is not the bar. */
  .boot-mark {
    position: relative; flex: none; isolation: isolate;
    width: 168px; height: 168px; border-radius: 50%;
    display: grid; place-items: center;
    background: var(--boot-well);
    box-shadow: var(--boot-well-shadow);
  }
  .boot-halo {
    position: absolute; inset: -5px; border-radius: 50%;
    background: var(--boot-ring);
    /* the ring is a stroke cut out of a disc, and a mask reads alpha, not
       colour; kept on the element so the well's background shows through */
    -webkit-mask: radial-gradient(farthest-side,
      transparent calc(100% - 3px), #000 calc(100% - 3px));
    mask: radial-gradient(farthest-side,
      transparent calc(100% - 3px), #000 calc(100% - 3px));
    animation: bootSpin 22s linear infinite;
  }
  @keyframes bootSpin {
    to { transform: rotate(1turn); }
  }
  /* The mascot itself, not a redrawn copy of it: the same cut-out the header
     and the launcher show, standing in the well. The picture brings its own
     transparent background, so it needs no disc and no border. The shadow is
     a drop-shadow for the same reason: it follows the silhouette instead of
     the box the PNG is drawn in. */
  .boot-fox-bob {
    position: relative; z-index: 1; display: grid; place-items: center;
    transform-origin: 50% 62%;
  }
  /* The bob is on the wrapper and the shadow on the picture: a filter on an
     animated element is re-rasterised every frame (see the backdrop's own
     note), and this shadow is a per-pixel blur of a 132px cut-out. */
  .boot-fox {
    width: 132px; height: 132px; display: block;
    /* The picture comes from the stylesheet, not from the markup: the image
       carries no src, so the first frame a child sees is already the child's
       own mascot. A src in the markup was the adults' fox, and the swap to
       this one waited for body.kids, which the app adds after the boot has
       painted - one frame of the wrong animal. */
    content: url("brand/kids-fox.png");
    filter: drop-shadow(0 10px 16px rgba(74, 58, 30, .22));
  }

  /* Every line in the brand block is centred on the card's axis: the
     wordmark, the English line and the Persian one under it. The Persian line
     is its own rtl run, so it needs the alignment said out loud as well as the
     direction - rtl on its own puts it against the right edge, which is what
     made the two lines look like two separate columns. */
  .boot-brand { display: grid; justify-items: center; gap: 4px; text-align: center; }
  .boot-name {
    font-size: 46px; font-weight: 800; letter-spacing: -1.8px;
    line-height: 1;
    /* The wordmark is a gradient clipped to the letters. It has to be built
       from inks, not from fills: a fill is chosen to sit behind text, so in
       the dark theme a fill-based gradient was a near-black run with the
       letters cut out of it - a title made of background. The greens and
       golds are declared in both blocks above. */
    background: linear-gradient(96deg, var(--boot-name-a) 0%,
      var(--boot-name-b) 40%, var(--boot-name-c) 64%, var(--boot-name-d) 96%);
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent; color: transparent;
  }
  .boot-tag {
    font-size: 14px; letter-spacing: .1px; color: var(--boot-tag-ink);
    line-height: 1.45; margin-top: 2px;
  }
  /* The second line is the meaning of the first, not a second slogan, so it is
     set as one block under it and isolated as Persian: its own punctuation has
     to read right to left even though the line above it is English. */
  .boot-tag em {
    display: block; margin-top: 3px; color: var(--boot-pct-ink); font-style: normal;
    font-family: var(--font-fa); direction: rtl; unicode-bidi: isolate;
    font-size: 11.5px; line-height: 1.95; text-align: center;
  }

  /* The three things the app does every day, as a preview of the product
     rather than as decoration: a loading screen is the one place a first-time
     reader sees the shape of the app before anything has loaded. */
  .boot-trio {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px;
    width: 100%;
  }
  .boot-tile {
    display: grid; justify-items: center; gap: 4px; text-align: center;
    padding: 15px 4px 13px; border-radius: 20px;
    background: var(--boot-tile-bg);
    border: 1px solid var(--boot-tile-line);
    box-shadow: var(--boot-tile-shadow);
  }
  .boot-tile svg { width: 23px; height: 23px; color: var(--boot-icon-ink); }
  /* Three labels in a third of a 390px phone: "An expression" has to fit on
     one line, or one tile grows taller than its neighbours and the row reads
     as three separate cards. */
  .boot-tile b {
    font-size: 11.5px; font-weight: 700; color: var(--boot-tile-ink);
    letter-spacing: 0;
  }
  .boot-tile small {
    font-family: var(--font-fa); font-size: 11px; color: var(--boot-tile-muted);
    direction: rtl; line-height: 1.7;
  }
  /* One thing the app actually does, said while the day is being read. */
  .boot-wait { width: 100%; display: grid; gap: 9px; }
  .boot-facts { display: grid; justify-items: center; gap: 1px; min-height: 34px; }
  .boot-fact, .boot-factfa { transition: opacity .45s ease; }
  .boot-fact {
    font-size: 11px; font-weight: 600; color: var(--boot-pct-ink); letter-spacing: .1px;
    text-align: center; line-height: 1.5;
  }
  .boot-factfa {
    font-family: var(--font-fa); font-size: 10.5px; color: var(--boot-meta-ink);
    direction: rtl; line-height: 1.9; text-align: center;
  }
  .boot-facts.swap .boot-fact, .boot-facts.swap .boot-factfa { opacity: 0; }
  /* The rule under the bar: two hairlines with an open book between them. It
     says "reading" with a picture rather than a sentence - the tagline above
     the tiles has already said what the day is. */
  .boot-foot {
    width: 100%; display: flex; align-items: center; gap: 14px;
    padding-top: 14px; color: var(--boot-foot-ink);
  }
  .boot-foot i { flex: 1 1 auto; height: 1px; background: currentColor; opacity: .45; }
  .boot-foot svg { width: 22px; height: 22px; flex: none; opacity: .9; }

  /* ---- the adults' loading page -----------------------------------------
     The two drawings are the design, and this is that design written as
     markup and rules, element for element: the hero strip is the drawings'
     own sky and fox (the top of brand/boot-day.webp or boot-night.webp, never
     the whole picture), and every part under it is built here - the glass
     sheet, the brand lockup with its brush stroke, the tagline between two
     hairlines, the three tiles, the seed medallion, the bar with its bead,
     the line under the bar with the number, and the crown rule.

     Nothing is painted on top of a finished loading page. The card that a
     child sees is a separate branch of the same overlay and is not in the
     tree on this band, so the two designs cannot stack.

     The bar is the only part that moves: it is painted from the same ratio as
     the number beside it, and the bead rides the filled end, so the bar, the
     bead and the number cannot come apart.

     The variables are declared twice - once for the daylight drawing and
     once for the night one - because each drawing answers its own palette:
     green and gold on cream, violet and amber on indigo. */
  .boot-adult { display: none; }
  html[data-band="kids"] .boot-adult { display: none; }
  html:not([data-band="kids"]) .boot { padding: 0; }
  html:not([data-band="kids"]) .boot {
    --boot-sky-end: #e6e9c2;
    background-color: #f4f1d6;
    background-image:
      radial-gradient(70% 44% at 84% 4%, rgba(255, 226, 150, .55), transparent 70%),
      radial-gradient(80% 50% at 8% 20%, rgba(212, 238, 172, .72), transparent 74%),
      linear-gradient(180deg, #faf7e3 0%, #f0f0d2 52%, #e6e9c2 100%);
  }
  html:not([data-band="kids"])[data-theme="dark"] .boot {
    --boot-sky-end: #2d1a5c;
    background-color: #1b1240;
    background-image:
      radial-gradient(64% 40% at 86% 2%, rgba(255, 168, 96, .32), transparent 70%),
      radial-gradient(78% 50% at 6% 22%, rgba(124, 96, 255, .40), transparent 72%),
      linear-gradient(178deg, #150f33 0%, #221650 48%, #2d1a5c 100%);
  }
  html:not([data-band="kids"]) .boot-in {
    width: 100%; max-width: none; height: 100%; margin: 0;
    padding: 0; border: 0; border-radius: 0;
    display: flex; flex-direction: column;
    background: none; box-shadow: none; overflow: visible;
    backdrop-filter: none; -webkit-backdrop-filter: none;
  }
  html:not([data-band="kids"]) .boot-in > *:not(.boot-adult) { display: none; }
  html:not([data-band="kids"]) .boot-adult {
    display: flex; flex-direction: column;
    width: 100%; max-width: 520px; min-height: 100%;
    margin: 0 auto;
    /* the daylight drawing: cream sheet, green into gold */
    --bc-sheet-1: rgba(255, 253, 244, .64);
    --bc-sheet-2: rgba(246, 245, 221, .46);
    --bc-sheet-line: rgba(255, 255, 255, .88);
    --bc-sheet-shadow: 0 30px 60px -32px rgba(80, 70, 20, .40),
      inset 0 1px 0 rgba(255, 255, 255, .92);
    --bc-logo-a: #6a8f1f; --bc-logo-b: #2f7f46;
    --bc-name-a: #4f8f2c; --bc-name-b: #6ea52c;
    --bc-name-c: #d2a32a; --bc-name-d: #e8892a;
    --bc-tag-ink: #4d6b2f;
    --bc-tile-bg: rgba(255, 255, 255, .52);
    --bc-tile-line: rgba(255, 255, 255, .80);
    --bc-tile-edge: rgba(255, 255, 255, .70);
    --bc-tile-ink: #2f4a24;
    --bc-tile-muted: #5e6b4b;
    --bc-ic-1: #2f8f4a; --bc-ic-2: #d9662a; --bc-ic-3: #2f7a46;
    --bc-ic-glow: rgba(120, 170, 60, .35);
    --bc-track-bg: linear-gradient(180deg, #e2e6c2, #d4d9ae);
    --bc-track-line: rgba(255, 255, 255, .62);
    --bc-fill: linear-gradient(90deg, #3f8b2b 0%, #7cb538 34%,
      #cfb62c 70%, #ee9c2a 100%);
    --bc-fill-glow: rgba(150, 190, 60, .45);
    --bc-bead-a: #fff8dd; --bc-bead-b: #f2b73e;
    --bc-bead-glow: rgba(245, 185, 70, .55);
    --bc-meta-ink: #4d6b2f; --bc-pct-ink: #2f6110; --bc-foot-ink: #4d6b2f;
    --bc-seed-rim: rgba(255, 255, 255, .75);
    --bc-seed-glass: radial-gradient(circle at 36% 26%, #ffffff,
      #f4f8e0 58%, #dbe8b8 100%);
  }
  /* the night drawing: indigo sheet, violet into gold, and the same order of
     parts - only the palette is answered again. The selector carries html so
     it outranks the daylight block above, which qualifies itself with
     :not([data-band="kids"]). */
  html[data-theme="dark"] .boot-adult {
    --bc-sheet-1: rgba(48, 31, 100, .76);
    --bc-sheet-2: rgba(26, 17, 58, .64);
    --bc-sheet-line: rgba(190, 160, 255, .24);
    --bc-sheet-shadow: 0 34px 70px -30px rgba(6, 2, 24, .85),
      inset 0 1px 0 rgba(255, 255, 255, .10);
    --bc-logo-a: #a06bff; --bc-logo-b: #ffc873;
    --bc-name-a: #c9baff; --bc-name-b: #b48cff;
    --bc-name-c: #ffc27a; --bc-name-d: #ffdd93;
    --bc-tag-ink: #d6cdf7;
    --bc-tile-bg: rgba(255, 255, 255, .07);
    --bc-tile-line: rgba(188, 166, 255, .22);
    --bc-tile-edge: rgba(255, 255, 255, .12);
    --bc-tile-ink: #efe9ff;
    --bc-tile-muted: #b8ade2;
    --bc-ic-1: #6cc2ff; --bc-ic-2: #b58cff; --bc-ic-3: #ffb15c;
    --bc-ic-glow: rgba(180, 140, 255, .40);
    --bc-track-bg: rgba(255, 255, 255, .09);
    --bc-track-line: rgba(255, 255, 255, .12);
    --bc-fill: linear-gradient(90deg, #a24bf5 0%, #e07fd6 42%,
      #ffb877 76%, #ffd98a 100%);
    --bc-fill-glow: rgba(226, 130, 240, .40);
    --bc-bead-a: #fff4cf; --bc-bead-b: #ffb64a;
    --bc-bead-glow: rgba(255, 190, 90, .70);
    --bc-meta-ink: #d8cff8; --bc-pct-ink: #ffd77a; --bc-foot-ink: #d8cff8;
    --bc-seed-rim: rgba(210, 190, 255, .35);
    --bc-seed-glass: radial-gradient(circle at 36% 26%,
      rgba(255, 255, 255, .58), rgba(176, 146, 255, .26) 62%,
      rgba(86, 56, 150, .38) 100%);
  }

  /* the hero: the top of the drawing, cropped to the fox and the books and
     faded into the sky the sheet sits on, so the two are one scene */
  /* The strip is the top of the drawing and nothing else. It was a box that
     grew to fill the screen and showed the drawing with object-fit:cover, so
     the drawing's own card - its branded sheet, its tagline - came into view
     and the panel's card was drawn over it: two logos, one above the other.
     The files are cut above that card, and the strip is now exactly their
     shape, so what the drawing has painted is never seen again here. */
  .boot-hero { position: relative; flex: 0 1 auto; min-height: 96px; width: 100%; overflow: hidden; }
  /* the picture is capped in height on a short screen and cropped from the
     top, so the fox and the books it sits on stay in frame and the part that
     leaves is empty sky at the top - never the books under the card */
  .boot-hero img { display: block; width: 100%; height: auto; max-height: 46vh; object-fit: cover; object-position: 50% 100%; }
  /* the drawing for the theme: one file is fetched, not two - the theme swaps
     the source, the way the child's mascot is swapped further down */
  [data-theme="dark"] .boot-adult .boot-art { content: url("brand/boot-hero-night.webp"); }
  .boot-hero::after {
    content: ''; position: absolute; inset: auto 0 0; height: 70px;
    background: linear-gradient(180deg, transparent, var(--boot-sky-end));
    pointer-events: none;
  }

  /* the sheet: frosted glass with a lit rim, the same object in both themes */
  .bcard {
    position: relative; z-index: 1; flex: none;
    /* The top edge sits below the fox and the book stack, never over them:
       the hero picture ends at the books, so any negative top margin paints
       the sheet across the fox's body and the books it sits on. A small
       positive gap keeps the card clear, and the tighter padding and foot
       margins below give that gap's height back so the sheet still fits. */
    margin: 10px 14px 14px; padding: 18px 16px 12px;
    border-radius: 30px;
    background-color: var(--bc-sheet-2);
    background-image: linear-gradient(168deg, var(--bc-sheet-1),
      var(--bc-sheet-2) 62%, var(--bc-sheet-2));
    border: 1px solid var(--bc-sheet-line);
    box-shadow: var(--bc-sheet-shadow);
    backdrop-filter: blur(20px) saturate(140%);
    -webkit-backdrop-filter: blur(20px) saturate(140%);
  }

  /* the lockup: the open book, the wordmark, and the brush stroke under it */
  .bcard-brand {
    display: flex; flex-wrap: wrap; justify-content: center;
    align-items: center; gap: 10px; text-align: center;
  }
  .bcard-logo { width: 42px; height: 42px; display: block; }
  .bcard-name {
    font-size: 37px; font-weight: 800; letter-spacing: -1.5px; line-height: 1;
    background: linear-gradient(96deg, var(--bc-name-a) 0%, var(--bc-name-b) 38%,
      var(--bc-name-c) 66%, var(--bc-name-d) 96%);
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent; color: transparent;
  }
  .bcard-brand::after {
    content: ''; flex: 0 0 100%; height: 3px; width: 64%;
    margin: 2px auto 0; border-radius: 3px;
    background: linear-gradient(90deg, transparent,
      var(--bc-name-b) 24%, var(--bc-name-c) 76%, transparent);
    opacity: .85;
  }

  /* the tagline: one line, a hairline either side, exactly as it is set */
  .bcard-tag {
    display: flex; align-items: center; gap: 10px;
    margin: 12px 2px 12px; color: var(--bc-tag-ink);
  }
  .bcard-tag i { flex: 1 1 auto; height: 1px; background: currentColor; opacity: .35; }
  .bcard-tag span { font-size: 13px; letter-spacing: .1px; white-space: nowrap; }

  /* the three things the day holds, as three glass tiles */
  .bcard-trio { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .bcard-tile {
    display: grid; justify-items: center; gap: 6px; text-align: center;
    padding: 15px 4px 12px; border-radius: 19px;
    background: var(--bc-tile-bg);
    border: 1px solid var(--bc-tile-line);
    box-shadow: inset 0 1px 0 var(--bc-tile-edge),
      0 12px 22px -18px rgba(20, 10, 50, .55);
  }
  .bcard-tile svg { width: 28px; height: 28px; }
  .bcard-tile:nth-child(1) svg { color: var(--bc-ic-1); filter: drop-shadow(0 0 6px var(--bc-ic-glow)); }
  .bcard-tile:nth-child(2) svg { color: var(--bc-ic-2); filter: drop-shadow(0 0 6px var(--bc-ic-glow)); }
  .bcard-tile:nth-child(3) svg { color: var(--bc-ic-3); filter: drop-shadow(0 0 6px var(--bc-ic-glow)); }
  .bcard-tile b { font-size: 11.5px; font-weight: 700; color: var(--bc-tile-ink); }
  .bcard-tile small {
    font-family: var(--font-fa); font-size: 10.5px; color: var(--bc-tile-muted);
    direction: rtl; line-height: 1.7;
  }

  /* the seed and its bar: a glass globe at the left, the bar beside it, and
     the line under the bar with the percentage at its right edge */
  .bcard-load {
    display: grid; grid-template-columns: auto 1fr; gap: 9px 11px;
    align-items: center; margin-top: 12px;
  }
  .bcard-seed {
    grid-row: 1 / span 2; position: relative;
    width: 58px; height: 58px; border-radius: 50%;
    background: var(--bc-seed-glass);
    border: 1px solid var(--bc-seed-rim);
    box-shadow: 0 0 20px var(--bc-bead-glow),
      inset 0 0 14px rgba(255, 255, 255, .18),
      inset 0 -8px 14px rgba(20, 10, 40, .22);
    display: grid; place-items: center;
  }
  .bcard-seed svg { width: 54px; height: 54px; display: block; }
  .bcard-track {
    position: relative; height: 13px; border-radius: 999px;
    background: var(--bc-track-bg);
    box-shadow: inset 0 0 0 1px var(--bc-track-line);
  }
  .bcard-track i {
    position: relative; display: block; width: 100%; height: 100%;
    border-radius: inherit; background: var(--bc-fill);
    box-shadow: 0 0 12px var(--bc-fill-glow);
    transform: scaleX(0); transform-origin: 0 50%;
  }
  /* the bead: centred on the filled end, so it reads as the head of the bar */
  .boot-bead {
    position: absolute; left: 0; top: 50%; width: 22px; height: 22px;
    margin: -11px 0 0 -11px; border-radius: 50%;
    background: radial-gradient(circle at 34% 28%, var(--bc-bead-a), var(--bc-bead-b));
    box-shadow: 0 0 12px var(--bc-bead-glow), 0 0 0 1px rgba(255, 255, 255, .35) inset;
  }
  .bcard-meta {
    display: flex; align-items: baseline; justify-content: space-between; gap: 8px;
    font-size: 12.5px; color: var(--bc-meta-ink);
  }
  .bcard-pct {
    flex: none; font-size: 19px; font-weight: 800;
    color: var(--bc-pct-ink); font-variant-numeric: tabular-nums;
  }
  .bcard-pct.tick { animation: bootTick .22s cubic-bezier(.2, 1.7, .5, 1); }

  /* the crown rule: two hairlines and a small crown between them */
  .bcard-foot {
    display: flex; align-items: center; gap: 12px;
    margin-top: 10px; color: var(--bc-foot-ink);
  }
  .bcard-foot i { flex: 1 1 auto; height: 1px; background: currentColor; opacity: .35; }
  .bcard-foot svg {
    width: 22px; height: 22px; flex: none; opacity: .95;
    color: var(--bc-name-c);
  }

  /* a phone that is shorter than the design keeps every part and gives the
     hero less room, rather than clipping the sheet's foot */
  @media (max-height: 700px) {
    .boot-hero { min-height: 96px; }
    .boot-hero img { max-height: 34vh; }
    .bcard { margin: 8px 12px 10px; padding: 14px 14px 10px; border-radius: 26px; }
    .bcard-name { font-size: 32px; }
    .bcard-logo { width: 36px; height: 36px; }
    .bcard-tag { margin: 10px 2px 10px; }
    .bcard-tile { padding: 12px 4px 10px; gap: 5px; }
    .bcard-tile svg { width: 24px; height: 24px; }
    .bcard-seed { width: 50px; height: 50px; }
    .bcard-seed svg { width: 47px; height: 47px; }
    .bcard-load { margin-top: 10px; }
    .bcard-foot { margin-top: 8px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .bcard-pct.tick { animation: none; }
  }
  /* ---- the child's loading page ---------------------------------------
     The adult boot is a glass card with a tagline, three labelled tiles, a
     rotating fact and a footer: four sentences to read before the app has
     opened. A child gets none of them. What is left is a cream sticker with
     the mascot on a sun blob, three hopping letters and a rainbow bar - one
     picture, no prose, legible to someone who cannot read either language.
     The band is set in the document head from the stored account, so this is
     painted on the first frame; nothing here waits for the app to boot. */
  .boot-kid { display: none; }
  html[data-band="kids"] .boot {
    background:
      radial-gradient(60% 40% at 8% 0%, rgba(255, 138, 61, .30), transparent 70%),
      radial-gradient(55% 36% at 96% 6%, rgba(52, 120, 246, .22), transparent 72%),
      radial-gradient(62% 42% at 50% 106%, rgba(237, 106, 168, .26), transparent 72%),
      linear-gradient(160deg, var(--k-bg) 0%, var(--k-surface) 55%, var(--k-surface-2) 100%);
    padding: max(20px, env(safe-area-inset-top)) 18px
             max(20px, env(safe-area-inset-bottom));
  }
  html[data-band="kids"] .boot-aurora { display: none; }
  html[data-band="kids"] .boot-in {
    width: min(100%, 420px); gap: 10px;
    padding: 34px 26px 22px; border-radius: 38px;
    border: 3px solid var(--k-boot-edge);
    background-color: var(--k-surface);
    background-image: linear-gradient(170deg, var(--k-surface) 0%, var(--k-surface-2) 100%);
    backdrop-filter: none; -webkit-backdrop-filter: none;
    box-shadow: 0 10px 0 var(--k-boot-foot),
      0 34px 60px -26px rgba(120, 70, 20, .50),
      0 0 0 12px rgba(255, 255, 255, .40),
      0 0 74px rgba(255, 176, 64, .28);
    /* it arrives with a bounce instead of a fade: the first thing a child sees
       should feel like it landed, not like it loaded */
    animation: bkCardIn .9s cubic-bezier(.2, 1.5, .4, 1) both;
  }
  @keyframes bkCardIn {
    0% { opacity: 0; transform: scale(.78) translateY(14px); }
    62% { opacity: 1; transform: scale(1.035) translateY(0); }
    100% { opacity: 1; transform: scale(1); }
  }
  /* the card's own glint is replaced by a slow warm pulse behind everything */
  html[data-band="kids"] .boot-in::after {
    display: block; content: ''; position: absolute; inset: -30%; z-index: 0;
    background: radial-gradient(circle at 50% 24%, rgba(255, 190, 80, .30), transparent 62%);
    animation: bkGlow 4.2s ease-in-out infinite; pointer-events: none;
  }
  html[data-band="kids"] .boot-mark {
    position: relative; isolation: isolate;
    width: 156px; height: 156px; border-radius: 46% 54% 52% 48% / 50% 46% 54% 50%;
    background: radial-gradient(circle at 34% 26%, var(--k-c8-w), var(--k-c8) 74%);
    box-shadow: 0 7px 0 var(--k-boot-sun), inset 0 -8px 0 rgba(255, 255, 255, .32),
      0 0 46px rgba(255, 196, 80, .55);
    animation: bkBob 2.4s ease-in-out infinite;
  }
  /* the sun's rays, a ring of soft wedges turning behind the mascot */
  html[data-band="kids"] .boot-mark::before {
    content: ''; position: absolute; inset: -46%; z-index: -1; border-radius: 50%;
    background: repeating-conic-gradient(from 0deg,
      rgba(255, 176, 60, .34) 0deg 6deg, transparent 6deg 21deg);
    -webkit-mask: radial-gradient(circle, transparent 46%, rgba(0, 0, 0, 1) 48%, rgba(0, 0, 0, 1) 60%, transparent 62%);
    mask: radial-gradient(circle, transparent 46%, rgba(0, 0, 0, 1) 48%, rgba(0, 0, 0, 1) 60%, transparent 62%);
    animation: bkSpin 26s linear infinite;
  }
  /* and a breathing glow under it, so the card is never a still picture */
  html[data-band="kids"] .boot-mark::after {
    content: ''; position: absolute; inset: -30%; z-index: -2; border-radius: 50%;
    background: radial-gradient(circle, rgba(255, 190, 80, .60), rgba(255, 190, 80, 0) 68%);
    animation: bkGlow 2.8s ease-in-out infinite;
  }
  html[data-band="kids"] .boot-halo { display: none; }
  html[data-band="kids"] .boot-fox { width: 146px; height: 146px; }
  html[data-band="kids"] .boot-name { font-size: 34px; letter-spacing: -.4px; }
  .boot-burst { position: absolute; inset: 0; pointer-events: none; z-index: -1; }
  .boot-burst i {
    position: absolute; left: 50%; top: 50%; width: 9px; height: 9px; border-radius: 50%;
    background: var(--k-c1); box-shadow: 0 0 10px rgba(255, 255, 255, .9);
    transform: translate(-50%, -50%) rotate(var(--a)) translateY(-40px) scale(.2);
    opacity: 0;
    animation: bkBurst 2.9s cubic-bezier(.2, .7, .3, 1) infinite;
    animation-delay: var(--d, 0s);
  }
  .boot-burst i:nth-child(2) { background: var(--k-c8); }
  .boot-burst i:nth-child(3) { background: var(--k-c3); }
  .boot-burst i:nth-child(4) { background: var(--k-c6); }
  .boot-burst i:nth-child(5) { background: var(--k-c5); }
  .boot-burst i:nth-child(6) { background: var(--k-c7); }
  .boot-burst i:nth-child(7) { background: var(--k-c2); }
  .boot-burst i:nth-child(8) { background: var(--k-c4); }
  html[data-band="kids"] .boot-tag,
  html[data-band="kids"] .boot-trio,
  html[data-band="kids"] .boot-facts,
  html[data-band="kids"] .boot-foot,
  html[data-band="kids"] .boot-meta,
  html[data-band="kids"] .loader { display: none; }
  html[data-band="kids"] .boot-wait { gap: 12px; }
  html[data-band="kids"] .boot-loading { gap: 0; }
  html[data-band="kids"] .boot-track {
    height: 18px; border-radius: 999px; background: var(--k-boot-track);
    box-shadow: inset 0 2px 0 rgba(120, 70, 20, .08), 0 0 18px rgba(255, 176, 64, .28);
  }
  html[data-band="kids"] .boot-track i {
    position: relative;
    background: linear-gradient(90deg, var(--k-c1) 0%, var(--k-c8) 34%,
      var(--k-c7) 62%, var(--k-c6) 100%);
    border-radius: 999px;
    box-shadow: 0 0 16px rgba(255, 176, 64, .55);
  }
  html[data-band="kids"] .boot-track i::before {
    content: ''; position: absolute; right: -4px; top: 50%; width: 22px; height: 22px;
    transform: translateY(-50%); border-radius: 50%;
    background: radial-gradient(circle, var(--k-c8) 0%, rgba(255, 205, 95, .85) 40%, rgba(255, 200, 90, 0) 74%);
    box-shadow: 0 0 22px rgba(255, 180, 60, .95);
    animation: bkGlow 1.7s ease-in-out infinite;
  }
  html[data-band="kids"] .boot-kid {
    position: relative; display: flex; align-items: flex-end; justify-content: center;
    width: 100%; height: 78px;
  }
  .boot-kid .bk-letters { display: flex; gap: 10px; align-items: flex-end; }
  .boot-kid .bk-letters i {
    width: 58px; height: 58px; display: grid; place-items: center;
    border-radius: 18px; font-style: normal; font-size: 32px; font-weight: 800;
    color: var(--k-on-primary);
    box-shadow: 0 6px 0 rgba(90, 45, 10, .24), 0 0 26px rgba(255, 255, 255, .70),
      inset 0 -5px 0 rgba(0, 0, 0, .10);
    animation: bkHop 1.35s cubic-bezier(.4, 1.5, .5, 1) infinite;
  }
  .boot-kid .bk-letters i:nth-child(1) { background: var(--k-c1); }
  .boot-kid .bk-letters i:nth-child(2) { background: var(--k-c3); animation-delay: .16s; }
  .boot-kid .bk-letters i:nth-child(3) { background: var(--k-c6); animation-delay: .32s; }
  .boot-kid .bk-fly { position: absolute; font-size: 20px; opacity: .95;
    animation: bkFloat 5.2s ease-in-out infinite; }
  .boot-kid .bk-a { left: 3%; top: 6px; animation-delay: -1s; }
  .boot-kid .bk-b { right: 5%; top: 0; animation-delay: -2.4s; }
  .boot-kid .bk-c { left: 15%; bottom: 2px; font-size: 18px; animation-delay: -3.3s; }
  .boot-kid .bk-d { right: 16%; bottom: 0; font-size: 17px; animation-delay: -.6s; }
  @keyframes bkHop {
    0%, 100% { transform: translateY(0) scale(1, 1); }
    35% { transform: translateY(-13px) scale(.96, 1.04); }
    60% { transform: translateY(0) scale(1.04, .96); }
  }
  @keyframes bkBurst {
    0% { opacity: 0; transform: translate(-50%, -50%) rotate(var(--a)) translateY(-42px) scale(.2); }
    18% { opacity: 1; }
    62% { opacity: 0; transform: translate(-50%, -50%) rotate(var(--a)) translateY(-104px) scale(1.15); }
    100% { opacity: 0; transform: translate(-50%, -50%) rotate(var(--a)) translateY(-104px) scale(.2); }
  }
  @keyframes bkSpin { to { transform: rotate(1turn); } }
  @keyframes bkGlow {
    0%, 100% { opacity: .55; }
    50% { opacity: 1; }
  }
  @keyframes bkFloat {
    0%, 100% { transform: translateY(0) rotate(-7deg); }
    50% { transform: translateY(-9px) rotate(9deg); }
  }
  @keyframes bkBob {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(-6px); }
  }
  @media (prefers-reduced-motion: reduce) {
    html[data-band="kids"] .boot-in,
    html[data-band="kids"] .boot-mark,
    html[data-band="kids"] .boot-in::after,
    html[data-band="kids"] .boot-mark::before,
    html[data-band="kids"] .boot-mark::after,
    html[data-band="kids"] .boot-track i::before,
    .boot-burst i,
    .boot-kid .bk-letters i,
    .boot-kid .bk-fly { animation: none; }
  }

  .boot-loading {
    width: 100%; display: flex; align-items: center; gap: 12px;
  }
  /* ---- the chronograph ------------------------------------------------
     A luxury loader is an object, not a spinner. A minute track, a seconds
     hand sweeping without a tick, a sub-dial counting in steps. It says the
     same thing as the bar beside it - work is being measured - and it says
     it in the app's own materials: gold, slate, warm glass. */
  .chrono { width: 42px; height: 42px; flex: 0 0 42px; position: relative; }
  .ch-face {
    position: absolute; inset: 0; border-radius: 50%;
    background: radial-gradient(circle at 34% 26%, var(--surf-1) 0%, var(--surf-3) 76%);
    border: 1px solid var(--line2);
    box-shadow: inset 0 1px 0 var(--edge-light), 0 6px 16px rgba(74,58,30,.20);
  }
  /* the minute track: sixty hairlines, one repeating conic at the rim */
  .ch-face::before {
    content: ''; position: absolute; inset: 3px; border-radius: 50%;
    background: repeating-conic-gradient(from 0deg,
      var(--ink-4) 0 1deg, transparent 1deg 6deg);
    /* the minute track is cut out of the dial with a mask, and a mask reads
       alpha, not colour: --mask is the token that stays black in both themes */
    -webkit-mask: radial-gradient(circle, transparent 0 63%, var(--mask) 65%);
    mask: radial-gradient(circle, transparent 0 63%, var(--mask) 65%);
    opacity: .55;
  }
  .ch-face::after {
    content: ''; position: absolute; inset: 8px; border-radius: 50%;
    border: 1px solid var(--line);
    opacity: .7;
  }
  .ch-hand {
    position: absolute; left: 50%; bottom: 50%;
    width: 1.5px; height: 40%; margin-left: -.75px; border-radius: 1px;
    background: linear-gradient(180deg, var(--gold-ink), var(--gold-line));
    transform-origin: 50% 100%;
    animation: chSweep 6s linear infinite;
  }
  .ch-cap {
    position: absolute; left: 50%; top: 50%; width: 6px; height: 6px;
    margin: -3px 0 0 -3px; border-radius: 50%;
    background: var(--gold-ink); box-shadow: 0 0 0 2px var(--surf-1);
  }
  .ch-sub {
    position: absolute; right: -3px; bottom: -3px; width: 15px; height: 15px;
    border-radius: 50%; overflow: hidden; background: var(--surf-1);
    border: 1px solid var(--line2);
  }
  .ch-sub i {
    position: absolute; inset: 0; border-radius: 50%;
    background: conic-gradient(var(--gold-ink) 0 22%, transparent 22% 100%);
    animation: chSub 6s steps(8, end) infinite;
  }
  @keyframes chSweep { to { transform: rotate(1turn); } }
  @keyframes chSub { to { transform: rotate(1turn); } }
  html[data-band="kids"] .chrono { display: none; }

  /* the counter lands with a small overshoot, the way a chronograph counter
     does; the class is re-applied only when the whole number changes */
  .boot-meta #bootpct.tick { animation: bootTick .22s cubic-bezier(.2, 1.7, .5, 1); }
  @keyframes bootTick {
    0% { transform: scale(1); }
    45% { transform: scale(1.16); }
    100% { transform: scale(1); }
  }

  /* ---- opening titles: the card's parts arrive in sequence ------------
     One block of glass fading in is a splash screen. The mark, the wordmark,
     the three tiles, the reading line and the footer each land a beat after
     the one above, so the eye is led down the card while the app boots under
     it. Adults only: a child's screen is one picture, not a sequence. */
  html:not([data-band="kids"]) .boot-mark,
  html:not([data-band="kids"]) .boot-brand,
  html:not([data-band="kids"]) .boot-tile,
  html:not([data-band="kids"]) .boot-wait,
  html:not([data-band="kids"]) .boot-foot { animation: bootRise .62s cubic-bezier(.22,1,.36,1) both; }
  html:not([data-band="kids"]) .boot-mark { animation-delay: .04s; }
  html:not([data-band="kids"]) .boot-brand { animation-delay: .16s; }
  html:not([data-band="kids"]) .boot-tile:nth-child(1) { animation-delay: .24s; }
  html:not([data-band="kids"]) .boot-tile:nth-child(2) { animation-delay: .30s; }
  html:not([data-band="kids"]) .boot-tile:nth-child(3) { animation-delay: .36s; }
  html:not([data-band="kids"]) .boot-wait { animation-delay: .44s; }
  html:not([data-band="kids"]) .boot-foot { animation-delay: .54s; }
  @keyframes bootRise {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: none; }
  }

  /* ---- the curtain ----------------------------------------------------
     The exit is part of the loader, not a fade after it: the whole sheet -
     card, bar, footer and all - travels up and off the screen, and the app
     opens behind it once it has cleared. (No Barba.js here: this is one
     document with no navigations to intercept, and the APK has no network
     for a CDN.)

     The sheet used to be masked away instead (a clip-path closing from the
     bottom edge). A mask cuts what is inside it, so the card's lower half and
     the progress bar were sliced off mid-flight while the chatroom showed
     through the gap below - the finish read as a clipped loader rather than
     as the loading page shifting up. Moving the sheet leaves its contents
     whole and lets the viewport's own edge do the cutting. */
  html:not([data-band="kids"]) .boot.gone {
    opacity: 1; visibility: visible;
    animation: bootCurtain .66s cubic-bezier(.5,0,.3,1) both;
    will-change: transform;
  }
  @keyframes bootCurtain {
    from { transform: translate3d(0, 0, 0); }
    to   { transform: translate3d(0, -101%, 0); }
  }
  /* The app is not on screen until the sheet is on its way out: fill-mode
     holds the first frame through the delay, so what the sheet uncovers is the
     backdrop, and the chatroom opens into it as the loader clears instead of
     being visible - already half-shown and zoomed - behind the moving sheet. */
  .app.boot-settle { animation: bootSettle .72s cubic-bezier(.22,1,.36,1) .28s both; }
  @keyframes bootSettle {
    from { opacity: 0; transform: scale(1.024); }
    to   { opacity: 1; transform: none; }
  }

  /* The bar counts sections that have actually landed, so it has to be a
     real width rather than an animation on a fixed timeline. Transform
     only, so filling it costs no layout on a phone. */
  .boot-track {
    position: relative; flex: 1 1 auto;
    height: 15px; border-radius: 999px;
    background: var(--boot-track-bg); overflow: hidden;
    box-shadow: inset 0 1px 0 rgba(255,255,255,.55),
      inset 0 0 0 1px var(--boot-track-line);
  }
  /* A stripe moving inside the filled part, so a bar that is waiting on a slow
     read still looks alive. Kept to the bar's own painted width. */
  .boot-track i::after {
    content: ""; position: absolute; inset: 0;
    background: repeating-linear-gradient(115deg,
      var(--glint-soft) 0 6px, transparent 6px 14px);
    animation: bootStripe 1.1s linear infinite;
  }
  @keyframes bootStripe {
    from { transform: translateX(-14px); }
    to   { transform: translateX(0); }
  }
  /* No transition here: the bar is repainted from the one eased ratio every
     frame (see Boot), and a transition on top of that would put the bar and
     the percentage back on two different clocks. */
  .boot-track i {
    position: relative;
    display: block; width: 100%; height: 100%; border-radius: inherit;
    background: var(--boot-fill);
    box-shadow: 0 0 14px var(--boot-fill-glow);
    transform: scaleX(0); transform-origin: 0 50%;
  }
  .boot-meta {
    width: 100%; display: flex; justify-content: space-between;
    align-items: baseline; gap: 8px;
    font-size: 13px; color: var(--boot-meta-ink);
  }
  .boot-meta .boot-left { font-size: 12px; }
  .boot-meta #bootpct {
    flex: none; color: var(--boot-pct-ink); font-weight: 800; font-size: 14.5px;
    font-variant-numeric: tabular-nums;
  }

  /* A phone shorter than the design gets the same card, drawn a size down,
     rather than a card whose foot is cut off. */
  @media (max-height: 720px) {
    .boot-in { gap: 12px; padding: 28px 20px 18px; }
    .boot-mark { width: 138px; height: 138px; }
    .boot-fox { width: 106px; height: 106px; }
    .boot-name { font-size: 38px; }
    .boot-tag { font-size: 13px; }
    .boot-tile { padding: 12px 6px 10px; gap: 3px; }
    .boot-facts { min-height: 30px; }
    .boot-foot { padding-top: 10px; gap: 10px; }
  }

  @media (prefers-reduced-motion: reduce) {
    .ch-hand, .ch-sub i, .boot-meta #bootpct.tick { animation: none; }
    .boot { transition: none; }
    .boot-in { animation: none; }
    .boot-in::after { animation: none; opacity: 0; }
    .boot-track i::after { animation: none; }
    .boot-aurora i, .boot-halo { animation: none; }
    .boot-fox-bob { animation: none; }
    .boot-track i { transition: none; }
    /* reduced motion still gets out, but by the shortest route: no curtain,
       no rise, no zoom - the sheet is just gone */
    html:not([data-band="kids"]) .boot.gone { animation: none; opacity: 0; visibility: hidden; }
    html:not([data-band="kids"]) .boot-mark, html:not([data-band="kids"]) .boot-brand,
    html:not([data-band="kids"]) .boot-tile, html:not([data-band="kids"]) .boot-wait,
    html:not([data-band="kids"]) .boot-foot { animation: none; }
    .app.boot-settle { animation: none; }
  }

`;

export const BOOT_MARKUP = `<div class="boot" id="boot" role="status" aria-live="polite"
     aria-label="Loading Fluentify / در حال بارگذاری">
    <div class="boot-aurora" aria-hidden="true">
      <i></i><i></i><i></i>
      <span class="boot-bub boot-bub-1"></span><span class="boot-bub boot-bub-2"></span>
      <span class="boot-bub boot-bub-3"></span><span class="boot-bub boot-bub-4"></span>
    </div>
    <div class="boot-in">
      <!-- The adult loading page: the picture for the theme, with the live
           readout drawn over the row it reserves for one. The child's card
           below is not drawn on this band - CSS shows one or the other. -->
      <!-- The adults' loading page, built from the design's own parts. The
           hero strip is the top of the drawing for the theme; the sheet, the
           lockup, the tagline, the tiles, the seed and the bar are markup and
           rules below it. -->
      <div class="boot-adult">
        <div class="boot-hero">
          <!-- the drawings' top only: cut above the card the drawing has
               already drawn, so this page's own card is the only one -->
          <img class="boot-art" src="brand/boot-hero-day.webp" alt="" width="800" height="666"
               fetchpriority="high" decoding="sync">
        </div>
        <div class="bcard">
          <div class="bcard-brand">
            <svg class="bcard-logo" viewBox="0 0 48 48" aria-hidden="true">
              <defs>
                <linearGradient id="bootLogo" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0" stop-color="var(--bc-logo-a)"/>
                  <stop offset="1" stop-color="var(--bc-logo-b)"/>
                </linearGradient>
              </defs>
              <path d="M24 8.5C19 6.2 13 6 8.5 8.8v28.4C13 34.4 19 34.6 24 37V8.5Z"
                    fill="url(#bootLogo)"/>
              <path d="M24 8.5C29 6.2 35 6 39.5 8.8v28.4C35 34.4 29 34.6 24 37V8.5Z"
                    fill="url(#bootLogo)" opacity=".78"/>
            </svg>
            <span class="bcard-name">Fluentify</span>
          </div>
          <div class="bcard-tag">
            <i></i><span>A step a day, a win a day</span><i></i>
          </div>
          <div class="bcard-trio" aria-hidden="true">
            <span class="bcard-tile">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
                   stroke-linecap="round" stroke-linejoin="round">
                <path d="M4.5 5.5A1.5 1.5 0 0 1 6 4h5v15H6a1.5 1.5 0 0 1-1.5-1.5Z"/>
                <path d="M19.5 5.5A1.5 1.5 0 0 0 18 4h-5v15h5a1.5 1.5 0 0 0 1.5-1.5Z"/>
              </svg>
              <b>A word</b><small>یک واژه</small>
            </span>
            <span class="bcard-tile">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
                   stroke-linecap="round" stroke-linejoin="round">
                <path d="M2.5 17.5 6.6 6.5l4.1 11"/>
                <path d="M4.2 14h4.8"/>
                <path d="M14 7.5h7.5"/>
                <path d="M17.7 7.5c0 4.4-2.1 7.6-5.7 9.8"/>
                <path d="M15.4 12.4c1.2 2.2 3.2 3.7 5.9 4.4"/>
              </svg>
              <b>An expression</b><small>یک عبارت</small>
            </span>
            <span class="bcard-tile">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
                   stroke-linecap="round" stroke-linejoin="round">
                <path d="M4 6.8A2.8 2.8 0 0 1 6.8 4h10.4A2.8 2.8 0 0 1 20 6.8v6.4A2.8 2.8 0 0 1 17.2 16H9l-4 4v-4.4A2.8 2.8 0 0 1 4 13.2Z"/>
                <circle cx="8.4" cy="10" r=".9" fill="currentColor" stroke="none"/>
                <circle cx="12" cy="10" r=".9" fill="currentColor" stroke="none"/>
                <circle cx="15.6" cy="10" r=".9" fill="currentColor" stroke="none"/>
              </svg>
              <b>A conversation</b><small>یک گفت‌وگو</small>
            </span>
          </div>
          <div class="bcard-load">
            <div class="bcard-seed" aria-hidden="true">
              <svg viewBox="0 0 60 60">
                <ellipse cx="30" cy="45" rx="16" ry="6.6" fill="#6b4326"/>
                <ellipse cx="30" cy="43" rx="16" ry="6" fill="#8a5730"/>
                <path d="M30 43V27" stroke="#4f9b3a" stroke-width="2.4" stroke-linecap="round"/>
                <path d="M30 31c-6.4 0-10.4-4-11.4-9.6 6.4 0 10.4 3.6 11.4 9.6Z" fill="#61b84a"/>
                <path d="M30 28c6 0 9.8-3.6 10.8-8.8-6 0-9.8 3.2-10.8 8.8Z" fill="#83d660"/>
              </svg>
            </div>
            <div class="bcard-track">
              <i class="boot-fill" id="bootfilladult"></i>
              <b class="boot-bead" aria-hidden="true"></b>
            </div>
            <div class="bcard-meta">
              <span>Getting your day ready…</span>
              <span class="bcard-pct" id="bootpctadult">0%</span>
            </div>
          </div>
          <div class="bcard-foot" aria-hidden="true">
            <i></i>
            <svg viewBox="0 0 32 32" fill="none">
              <path d="M6.5 23.5h19" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
              <path d="M7.5 22 6.5 11.8l6.2 4.4L16 7.5l3.3 8.7 6.2-4.4L24.5 22Z"
                    fill="currentColor" opacity=".9"/>
            </svg>
            <i></i>
          </div>
        </div>
      </div>
      <div class="boot-mark" aria-hidden="true">
        <span class="boot-halo"></span>
        <!-- the burst: eight sparks thrown outward from the mascot, each its
             own hue, staggered so the ring never fires all at once. It is the
             child's band that gives them colours; on the adult card the ring
             and the wordmark are the only colour. -->
        <span class="boot-burst"><i style="--a:0deg;--d:0s"></i><i style="--a:45deg;--d:.35s"></i><i style="--a:90deg;--d:.7s"></i><i style="--a:135deg;--d:1.05s"></i><i style="--a:180deg;--d:1.4s"></i><i style="--a:225deg;--d:1.75s"></i><i style="--a:270deg;--d:2.1s"></i><i style="--a:315deg;--d:2.45s"></i></span>
        <span class="boot-fox-bob">
          <!-- No src here: the picture for this band is named in the
               stylesheet, so a child's device never asks for the adults' fox
               and cannot paint it for a single frame. -->
          <img class="boot-fox" alt="" width="132"
               height="132" fetchpriority="high" decoding="sync">
        </span>
      </div>
      <div class="boot-brand">
        <div class="boot-name">Fluentify</div>
        <div class="boot-tag">A step a day, a win a day
          <em dir="rtl" lang="fa">هر روز یک قدم، هر روز یک برد</em></div>
      </div>
      <div class="boot-trio" aria-hidden="true">
        <span class="boot-tile">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
               stroke-linecap="round" stroke-linejoin="round">
            <path d="M4.5 5.5A1.5 1.5 0 0 1 6 4h5v15H6a1.5 1.5 0 0 1-1.5-1.5Z"/>
            <path d="M19.5 5.5A1.5 1.5 0 0 0 18 4h-5v15h5a1.5 1.5 0 0 0 1.5-1.5Z"/>
          </svg>
          <b>A word</b><small>یک واژه</small>
        </span>
        <span class="boot-tile">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
               stroke-linecap="round" stroke-linejoin="round">
            <path d="M9 7H6.5A1.5 1.5 0 0 0 5 8.5v0A1.5 1.5 0 0 0 6.5 10H9V6.5A1.5 1.5 0 0 0 7.5 5"/>
            <path d="M15 17h2.5a1.5 1.5 0 0 0 1.5-1.5v0a1.5 1.5 0 0 0-1.5-1.5H15v3.5a1.5 1.5 0 0 0 1.5 1.5"/>
            <path d="M9 17H6.5A1.5 1.5 0 0 1 5 15.5v0A1.5 1.5 0 0 1 6.5 14H9v3.5A1.5 1.5 0 0 1 7.5 19"/>
            <path d="M15 7h2.5A1.5 1.5 0 0 1 19 8.5v0A1.5 1.5 0 0 1 17.5 10H15V6.5A1.5 1.5 0 0 1 16.5 5"/>
          </svg>
          <b>An expression</b><small>یک عبارت</small>
        </span>
        <span class="boot-tile">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
               stroke-linecap="round" stroke-linejoin="round">
            <path d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v7A2.5 2.5 0 0 1 17.5 16H9l-4 4v-4.2A2.5 2.5 0 0 1 4 13.5Z"/>
          </svg>
          <b>A conversation</b><small>یک گفت‌وگو</small>
        </span>
      </div>
      <div class="boot-wait">
        <div class="boot-facts" id="bootfacts">
          <span class="boot-fact" id="bootfact">50 graded stories, A1 to C1</span>
          <span class="boot-factfa" id="bootfactfa" dir="rtl" lang="fa">۵۰ داستان سطح‌بندی‌شده، از A1 تا C1</span>
        </div>
        <div class="boot-loading" aria-hidden="true">
          <!-- A chronograph instead of a spinner: a minute track, a seconds
               hand on a continuous sweep, and a sub-dial that ticks. The bar
               beside it is the same measurement in the plain. -->
          <div class="chrono">
            <span class="ch-face"><i class="ch-hand"></i><i class="ch-cap"></i></span>
            <span class="ch-sub"><i></i></span>
          </div>
          <div class="boot-track"><i id="bootfill"></i></div>
        </div>
        <div class="boot-meta">
          <span class="boot-left">Getting your day ready</span>
          <span id="bootpct">0%</span>
        </div>
      </div>
      <!-- The child's loading page: a sticker, a mascot, three bouncing
           letters and a rainbow bar. No sentence anywhere - the words on the
           adult version (tagline, three tiles, rotating facts, footer) are
           hidden by CSS when the account is a child's. -->
      <div class="boot-kid" aria-hidden="true">
        <span class="bk-fly bk-a">✏️</span>
        <span class="bk-fly bk-b">🌟</span>
        <span class="bk-fly bk-c">🎈</span>
        <span class="bk-fly bk-d">📚</span>
        <span class="bk-letters"><i>A</i><i>B</i><i>C</i></span>
      </div>
      <div class="boot-foot" aria-hidden="true">
        <i></i>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"
             stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 6.5C10.5 5.2 8.4 4.5 6 4.5H3.5v13H6c2.4 0 4.5.7 6 2 1.5-1.3 3.6-2 6-2h2.5v-13H18c-2.4 0-4.5.7-6 2Z"/>
          <path d="M12 6.5v13"/>
        </svg>
        <i></i>
      </div>
    </div>
  </div>
`;
