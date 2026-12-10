/* ---- the certificate sheet ----------------------------------------------
 * The page's `const Cert`, ported whole. The sheet is #cert / #certsheet and
 * its markup, ids, classes and CSS are unchanged; only the print bridge comes
 * from outside, because Windows has window.print() and Android has the
 * WebView's own adapter.
 */
import type { AndroidPrintPort, CertApi, CertificateData } from './types';

export interface CertPorts {
  androidPrint(): AndroidPrintPort | undefined;
}

/* Who signs the sheet, and the office the signature stands for. One
   constant, so the hand at the start of the line and the printed name at the
   end of it can never drift apart. */
const HEAD = { name: 'Ghazal Poortaghi', title: 'Head of Fluentify' };

const ESCAPES: Record<string, string> = {
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;',
};

const esc = (s: unknown) =>
  String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ESCAPES[c] ?? c);

function code(text: string): string {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0).toString(36).toUpperCase().padStart(6, '0').slice(0, 6);
}

function ident(data: CertificateData): string {
  const d = new Date(data.at as string);
  const day = String(d.getDate()).padStart(2, '0');
  const month = String(d.getMonth() + 1).padStart(2, '0');
  return `FL-${d.getFullYear()}${month}${day}-${code(data.name + '|' + data.band + '|' + data.at)}`;
}

/* The serial is the short form a person reads down a phone; the
   verification id keeps the issue date in it, so the two together say when
   the sheet was issued and which attempt it was. */
function serial(data: CertificateData): string {
  const d = new Date(data.at || Date.now());
  return `FL-${d.getFullYear()}-${code(ident(data)).slice(0, 4)}`;
}

function render(data: CertificateData): string {
  const id = ident(data);
  const serialNo = serial(data);
  const when = new Date(data.at || Date.now());
  const date = when.toLocaleDateString('en-US',
    { day: 'numeric', month: 'long', year: 'numeric' });
  return `
      <div class="certinner">
        <header class="certhead">
          <span class="certmark"><img src="brand/fox-mark.png" alt="" width="34" height="34"></span>
          <div class="certword">
            <b>Fluentify</b>
            <span>Language learning · آموزش زبان</span>
          </div>
          <div class="certseal" role="img" aria-label="CEFR certified level">
            <svg viewBox="0 0 100 100" aria-hidden="true" focusable="false">
              <defs><path id="certsealArc" d="M 7 52 A 43 43 0 0 1 93 52"/></defs>
              <circle class="seal-ring" cx="50" cy="50" r="48"/>
              <circle class="seal-ring-in" cx="50" cy="50" r="37"/>
              <text class="seal-arc"><textPath href="#certsealArc" startOffset="50%" text-anchor="middle">CERTIFIED LEVEL</textPath></text>
              <text class="seal-core" x="50" y="56" text-anchor="middle">CEFR</text>
            </svg>
          </div>
        </header>
        <div class="certbody">
          <p class="certkick">Certificate of level</p>
          <h2 class="certname" dir="auto">${esc(data.name)}</h2>
          <svg class="certorn" viewBox="0 0 120 12" aria-hidden="true" focusable="false">
            <g fill="none" stroke="currentColor" stroke-width=".8" stroke-linecap="round">
              <path d="M4 6h34M82 6h34"/>
              <path d="M60 1.6 64.4 6 60 10.4 55.6 6z"/>
              <path d="M46 6c3-3 7-3 10 0-3 3-7 3-10 0z"/>
              <path d="M74 6c-3-3-7-3-10 0 3 3 7 3 10 0z"/>
            </g>
          </svg>
          <p class="certlead">has completed the Fluentify level assessment and reached</p>
          <div class="certlevel">
            <span class="certlv-code">${esc(data.band || 'Pre-A1')}</span>
            <span class="certlv-meta"><b>${esc(data.label)}</b><em>CEFR level · سطح</em></span>
          </div>
          <p class="certline">${esc(data.can)}</p>
          <p class="certfa" dir="rtl" lang="fa">سطح ${esc(data.band || 'Pre-A1')} در چارچوب مرجع اروپایی (CEFR) — ${esc(data.labelFa || '')}</p>
        </div>
        <dl class="certfacts">
          <div><dt>Issued</dt><dd>${esc(date)}</dd></div>
          <div><dt>Serial no.</dt><dd class="certid">${esc(serialNo)}</dd></div>
          <div><dt>Verification ID</dt><dd class="certid">${esc(id)}</dd></div>
        </dl>
        <footer class="certfoot">
          <div class="certparty">
            <div class="certglyph">
              <img class="certink" src="brand/signature.png" alt="Signature of ${esc(HEAD.name)}" width="66" height="96">
            </div>
            <span class="certrule"></span>
            <span class="certlab">Signature</span>
          </div>
          <div class="certparty">
            <div class="certglyph"><b class="certprint">${HEAD.name}</b></div>
            <span class="certrule"></span>
            <span class="certlab">${HEAD.title}</span>
          </div>
        </footer>
      </div>`;
}

export function createCert(ports: CertPorts): CertApi {
  let current: CertificateData | null = null;

  function open(data: CertificateData): void {
    current = data;
    const sheet = document.getElementById('certsheet');
    const wrap = document.getElementById('cert');
    if (!sheet || !wrap) return;
    sheet.innerHTML = render(data);
    wrap.hidden = false;
    document.getElementById('certpdf')?.focus({ preventScroll: true });
  }

  function close(): void {
    const wrap = document.getElementById('cert');
    if (wrap) wrap.hidden = true;
  }

  function pdf(): void {
    /* The platform's print path *is* the PDF generator: "Save as PDF" in the
       dialog writes the same vector page the stylesheet draws, with the text
       still text. Both engines name the file after the page title, so the
       title becomes the one this sheet wants while it prints, and goes back
       afterwards. */
    const wasTitle = document.title;
    if (current && current.name) {
      document.title = 'Fluentify certificate — ' + String(current.name).trim();
    }
    const restore = () => {
      document.title = wasTitle;
      window.removeEventListener('afterprint', restore);
    };
    window.addEventListener('afterprint', restore);
    setTimeout(restore, 60000);
    /* Android has no window.print(); the WebView's print adapter does the
       same job and the same print stylesheet applies inside it. */
    const bridge = ports.androidPrint();
    if (bridge && typeof bridge.print === 'function') {
      try { bridge.print(); return; } catch (e: any) { /* fall through */ }
    }
    window.print();
  }

  function bind(): void {
    const wrap = document.getElementById('cert');
    if (!wrap || wrap.dataset.ready) return;
    wrap.dataset.ready = '1';
    wrap.addEventListener('click', (e: any) => {
      if (e.target === wrap) { close(); return; }
      const btn = e.target.closest('[data-cert]');
      if (!btn) return;
      if (btn.dataset.cert === 'close') close();
      if (btn.dataset.cert === 'pdf') pdf();
    });
  }

  return { open, close, pdf, bind, render, ident, serial };
}

export { ident, serial, render };
