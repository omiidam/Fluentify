/* The account gate, the session and the account panel.
 *
 * This is the page's `const Auth` object, ported whole: the password rule and
 * its blocklist, the local credential (PBKDF2, 150,000 iterations, a random
 * salt), the seven-day sliding session, recovery, and the panel that reads
 * the profile and edits it. The storage keys, the record shape and every
 * message are unchanged, so a device that signed in before this moved reads
 * back the same account and the same session.
 *
 * The network client, the band switch, the kids layer and Home's plan sheet
 * arrive through the ports, lazily, because the page builds them after this
 * module and Home reads Auth on its first paint.
 */
import type { AuthApi, AuthPorts } from './types';

export function createAuth(ports: AuthPorts): AuthApi {
  const cloud = () => ports.cloud();
  const experience = () => ports.experience();
  const kids = () => ports.kids();
  const faces = () => ports.faces();
  const study = () => ports.study();
  const errors = () => ports.errors();
  const slip = () => ports.slip();
  const anim = () => ports.anim();
  const theme = () => ports.theme();
  const ACCOUNT = 'fluentify.auth.account';
  const SESSION = 'fluentify.auth.session';
  const DAYS = 7;
  const DAY = 86400000;
  const ITER = 150000;

  let account: any = null, session: any = null, tab: any = 'signin';
  let lastTouch = 0;

  const $ = (id: any): any => document.getElementById(id);
  /* A list of elements, typed once: the page's markup is the contract. */
  const all = (sel: string): any[] => Array.from(document.querySelectorAll(sel));
  const read = (k: any, d: any) => {
    try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; }
    catch (e: any) { return d; }
  };
  const write = (k: any, v: any) => {
    try { localStorage.setItem(k, JSON.stringify(v)); } catch (e: any) { /* private */ }
  };
  const drop = (k: any) => { try { localStorage.removeItem(k); } catch (e: any) { /* private */ } };
  const esc = (s: any) => String(s == null ? '' : s)
    .replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'} as Record<string, string>)[c] || c);

  const b64 = (bytes: any) => btoa(Array.from(bytes as ArrayLike<number>)
    .map((b) => String.fromCharCode(b)).join(''));
  const unb64 = (s: any) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

  const canHash = () => !!(window.crypto && crypto.subtle && crypto.getRandomValues);

  async function derive(password: any, salt: any, iterations: any) {
    const key = await crypto.subtle.importKey(
      'raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveBits']);
    const bits = await crypto.subtle.deriveBits(
      {name: 'PBKDF2', salt: unb64(salt), iterations, hash: 'SHA-256'}, key, 256);
    return b64(new Uint8Array(bits));
  }

  const newSalt = () => {
    const a = new Uint8Array(16);
    crypto.getRandomValues(a);
    return b64(a);
  };

  /* ---- pure arithmetic, tested by tools/check_auth.py ------------------- */
  function sessionLeft(st: any, now: any) {
    return st && typeof st.seen === 'number' ? Math.max(0, st.seen + DAYS * DAY - now) : 0;
  }
  /* A server-authenticated session also has an offline boundary. The local
     sliding window keeps the app usable on a plane; once the account has not
     been confirmed by the server for the configured grace period, the app
     stops treating the device as signed in and asks for the network again. */
  function graceLeft(st: any, now: any) {
    if (!st || !st.server) return Infinity;
    const days = cloud()?.CFG?.graceDays ?? 14;
    const at = Number(st.verifiedAt) || 0;
    return at ? Math.max(0, at + days * DAY - now) : 0;
  }
  const isOpen = (st: any, now: any) => sessionLeft(st, now) > 0 && graceLeft(st, now) > 0;
  const online = () => !!cloud()?.enabled;

  /* Server error codes translated into the two-language voice of this card. */
  function cloudPair(err: any) {
    const code = (err && err.code) || 'network';
    const pairs: Record<string, string[]> = {
      network: ['The server cannot be reached. Connect to the internet and try again.',
                'سرور در دسترس نیست؛ اتصال اینترنت را بررسی کن.'],
      invalid_credentials: ['Wrong username or password.', 'نام کاربری یا گذرواژه نادرست است.'],
      account_suspended: ['This account is suspended. Contact support.',
                          'این حساب معلق شده است؛ با پشتیبانی تماس بگیر.'],
      account_disabled: ['This account is not available.', 'این حساب در دسترس نیست.'],
      account_unverified: ['Verify your email before signing in.',
                           'پیش از ورود، ایمیلت را تأیید کن.'],
      account_exists: ['That username or email already has an account.',
                       'این نام کاربری یا ایمیل از قبل حساب دارد.'],
      rate_limited: ['Too many attempts. Wait a few minutes and try again.',
                     'تلاش‌ها زیاد شد؛ چند دقیقه بعد دوباره امتحان کن.'],
      session_expired: ['Your session expired. Sign in again.', 'نشست تمام شد؛ دوباره وارد شو.'],
      invalid_token: ['That reset link is invalid or expired.', 'این پیوند بازیابی نامعتبر یا منقضی است.'],
      weak_password: ['The server rejected that password. Choose another.',
                      'سرور این گذرواژه را نپذیرفت؛ یکی دیگر انتخاب کن.'],
    };
    return pairs[code] || [String((err && err.message) || 'The request failed.'),
                           'درخواست انجام نشد.'];
  }

  /* ---- the password rule ------------------------------------------------
     Four requirements, and they are requirements rather than hints: eight
     characters at least, both cases, letters with digits, and one symbol from
     @#$%!. The blocklist below still runs on top, because a policy that only
     counts character classes is satisfied by "Password1!" - the first line of
     every cracking dictionary. The ceiling exists so a novel cannot stall the
     KDF; 128 is double the 64 a verifier is required to accept.

     One concession to the Persian half of the app: a password with no Latin
     letters cannot be mixed-case, because the script has no case at all. The
     case rule counts as met when there is no Latin to case, and every other
     rule still applies, so a Persian password is asked for a number and a
     symbol exactly like an English one. */
  const MIN_PASS = 8, MAX_PASS = 128;
  const SPECIAL = '@#$%!';
  const SPECIAL_RE = /[@#$%!]/;

  /* The rules in the order the card draws them: one segment of the meter and
     one line of the list each, so the bar and the ticks cannot disagree. */
  const RULES: [string, string][] = [
    ['length', 'At least 8 characters'],
    ['case', 'Upper and lower case'],
    ['digits', 'Letters and numbers'],
    ['special', 'One of @ # $ % !'],
  ];

  function ruleCheck(pass: any): Record<string, boolean> {
    const p = String(pass || '');
    const latin = /[A-Za-z]/.test(p);
    return {
      length: p.length >= MIN_PASS && p.length <= MAX_PASS,
      case: latin ? /[A-Z]/.test(p) && /[a-z]/.test(p) : p.length > 0,
      digits: /[A-Za-z\u0600-\u06FF]/.test(p) && /[0-9]/.test(p),
      special: SPECIAL_RE.test(p),
    };
  }

  /* An address, checked as far as it can be without a mail server: one @, a
     dotted domain, no spaces. Anything stricter rejects addresses that are
     legal, and anything looser accepts typos that make recovery impossible. */
  const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/;
  function emailProblem(email: any) {
    const e = String(email || '').trim();
    if (!e) return ['Enter your email, so this account can be recovered.',
                    'ایمیلت را وارد کن تا این حساب قابل بازیابی باشد.'];
    if (e.length > 254) return ['That email is longer than any address can be.',
                                'این ایمیل از بلندترین نشانی ممکن هم بلندتر است.'];
    if (!EMAIL_RE.test(e)) return ['That does not look like an email address.',
                                   'این شکل یک نشانی ایمیل نیست.'];
    return null;
  }

  /* The passwords a cracker tries first. Short on purpose - a real blocklist
     is megabytes and this file ships offline - but it covers the shapes people
     reach for: the classics, their keyboard-walk cousins, and the padded ones
     ("password123456") that a length rule alone would wave through. Compared
     after folding: case, separators and the usual leet substitutions. */
  const WEAK_PASSWORDS = [
    'password', 'passw0rd', 'passwordpassword', 'qwerty', 'qwertyuiop',
    'letmein', 'welcome', 'iloveyou', 'admin', 'administrator', 'monkey',
    'dragon', 'sunshine', 'princess', 'football', 'baseball', 'superman',
    'trustnoone', 'abc123', 'abcdefghijk', '123456789012', '1234567890123',
    'qwertyuiopas', 'asdfghjklzxc', 'zxcvbnmasdf', 'correcthorsebattery',
    'changeme', 'secretpassword', 'mypassword', 'thisismypassword',
    'fluentify', 'iraniraniran', 'iran123456789', 'tehran1234567',
  ];

  /* One normal form for both jobs: lower-case, fold the substitutions that turn
     a blocked word into a "new" one, then drop everything that is not a letter
     or a digit. "@" becomes "a" before it can be stripped, which is the whole
     point - P@ssw0rd is a password, not a consonant cluster.
     A second form drops trailing digits, so "password1234" and
     "qwertyuiop2024" stop being different passwords. */
  function leetFold(pass: any) {
    let raw = String(pass).toLowerCase();
    /* A trailing run of digits is padding, not spelling - but only when a word
       is left behind it, so "123456789012" is still its own password. */
    const tail = raw.match(/\d{2,}$/);
    if (tail && raw.length - tail[0].length >= 3) raw = raw.slice(0, -tail[0].length);
    return raw
      .replace(/[0]/g, 'o').replace(/[1!|]/g, 'l').replace(/[3]/g, 'e')
      .replace(/[4@]/g, 'a').replace(/[5$]/g, 's').replace(/[7]/g, 't')
      .replace(/[^a-z0-9\u0600-\u06FF]/g, '');
  }
  function passForms(pass: any) {
    /* Three readings, because all three are real: the password as typed, the
       same with the padded digits off ("password123456"), and the folded one
       ("P@ssw0rd1234"). A blocked word is blocked in any of them. */
    const raw = String(pass).toLowerCase();
    const plain = raw.replace(/[^a-z0-9\u0600-\u06FF]/g, '');
    return [plain, plain.replace(/\d+$/, ''), leetFold(pass)];
  }

  function weakReason(pass: any, user: any, name: any) {
    const forms = passForms(pass);
    if (!forms[0]) return ['Choose a password, not punctuation.', 'یک گذرواژه انتخاب کن، نه فقط نشانه.'];
    for (const form of forms) {
      if (form && WEAK_PASSWORDS.indexOf(form) !== -1) {
        return ['That password is on every list a cracker tries first. Pick another.',
                'این گذرواژه در اولین فهرستی است که هر نفوذگر امتحان می‌کند؛ یکی دیگر انتخاب کن.'];
      }
    }
    if (/^(.)\1+$/.test(pass)) {
      return ['One repeated character is not a password.', 'یک نویسهٔ تکراری گذرواژه نیست.'];
    }
    const u = leetFold(user || '');
    if (u.length >= 3 && forms[0].indexOf(u) !== -1) {
      return ['Do not build the password out of your username.',
              'گذرواژه را از نام کاربری نساز.'];
    }
    const parts = String(name || '').toLowerCase().split(/\s+/)
      .map((w) => leetFold(w)).filter((w) => w.length >= 3);
    for (const part of parts) {
      if (forms[0].indexOf(part) !== -1) {
        return ['Do not build the password out of your name.',
                'گذرواژه را از نام خودت نساز.'];
      }
    }
    /* A run of one key is the other thing a length rule waves through:
       "aaaaaaaaaaaa" is caught above, "abcdabcdabcd" and "qwertyqwerty" here. */
    if (/^(.{2,6})\1+$/.test(pass)) {
      return ['A repeated pattern is easy to guess. Use a phrase instead.',
              'الگوی تکراری حدس‌زدنی است؛ یک عبارت به کار ببر.'];
    }
    return null;
  }

  /* 0-4 for the meter: one segment per requirement met, so the bar says the
     same thing as the tick list. Nothing here is a promise about entropy,
     which is why the top label says "strong", not "unbreakable". */
  function strength(pass: any, user: any, name: any) {
    const p = String(pass || '');
    const rules = ruleCheck(p);
    if (!p) {
      return {score: 0, label: 'Empty', labelFa: 'خالی', ok: false,
              weak: false, rules};
    }
    let score = RULES.filter(([key]) => rules[key]).length;
    const weak = weakReason(p, user, name);
    if (weak) score = 0;
    score = Math.max(0, Math.min(4, score));
    const labels: string[][] = [['Too weak', 'بسیار ضعیف'], ['Weak', 'ضعیف'],
                    ['Fair', 'قابل قبول'], ['Good', 'خوب'], ['Strong', 'قوی']];
    /* A blocked password is not "too weak" - it can meet all four rules and
       still be the first thing a cracker tries - so the word has to say why. */
    if (weak) labels[0] = ['Too common', 'رایج'];
    const pick = labels[score] as string[];
    return {score, label: pick[0] ?? '', labelFa: pick[1] ?? '',
            ok: !weak && score === 4, weak: !!weak, rules};
  }

  /* Everything the password has to satisfy, in one list of complaints, so the
     gate and the recovery screen cannot drift apart: resetting a forgotten
     password is no more allowed to be weaker than choosing one. */
  function passwordProblems(pass: any, user: any, name: any) {
    const errors = [];
    if (pass.length < MIN_PASS) {
      errors.push(['Password: at least ' + MIN_PASS + ' characters.',
                   'گذرواژه: دست‌کم ۸ نویسه.']);
      return errors;
    }
    if (pass.length > MAX_PASS) {
      errors.push(['Password: ' + MAX_PASS + ' characters at most.',
                   'گذرواژه: حداکثر ۱۲۸ نویسه.']);
      return errors;
    }
    const weak = weakReason(pass, user, name);
    if (weak) { errors.push(weak); return errors; }
    /* The message names the rule that is actually missing, because "use a
       stronger password" tells the learner nothing about which of the four
       bars is not met. */
    const rules = ruleCheck(pass);
    const missing = RULES.filter(([key]) => !rules[key]).map(([, text]) => text.toLowerCase());
    if (missing.length) {
      errors.push(['Password: also needs ' + missing.join(', ') + '.',
                   'گذرواژه باید حرف بزرگ و کوچک، حرف و رقم، و یکی از @#$%! را داشته باشد.']);
    }
    return errors;
  }

  function validate(fields: any, hasAccount: any) {
    const name = String(fields.name || '').trim().replace(/\s+/g, ' ');
    const user = String(fields.user || '').trim();
    const pass = String(fields.pass || '');
    const pass2 = String(fields.pass2 || '');
    const email = String(fields.email || '').trim();
    /* One number, one purpose: age picks the experience, and it is required
       at sign-up because the app cannot choose between two interfaces on a
       guess. Checked here with the same function the gate uses. */
    const age = experience().cleanAge(fields.age);
    const errors = [];
    if (!hasAccount) {
      if (name.length < 2) errors.push(['Enter your full name.', 'نام و نام خانوادگی را وارد کن.']);
      /* No \p{L}: unicode property escapes throw at parse time on older
         WebViews, which would take the whole gate down. Digits are the only
         thing a name must not carry, and a name in any script must pass. */
      if (/[\d<>]/.test(name)) {
        errors.push(['The name cannot contain digits.', 'نام نمی‌تواند رقم داشته باشد.']);
      }
      const mail = emailProblem(email);
      if (mail) errors.push(mail);
      if (age == null) {
        errors.push(['Enter your age as a whole number from 0 to 120.',
                     'سن را به‌صورت عددی درست بین ۰ تا ۱۲۰ بنویس.']);
      }
    }
    if (!/^[a-zA-Z0-9._-]{3,32}$/.test(user)) {
      errors.push(['Username: 3–32 letters, digits, dot, dash or underscore.',
                   'نام کاربری: ۳ تا ۳۲ حرف یا رقم، نقطه، خط تیره یا زیرخط.']);
    }
    errors.push(...passwordProblems(pass, user, name));
    if (!hasAccount && pass !== pass2) {
      errors.push(['The two passwords do not match.', 'دو گذرواژه یکسان نیستند.']);
    }
    return {ok: errors.length === 0, errors, name, user, email, pass, age};
  }

  /* ---- the overlay ------------------------------------------------------ */
  function setTab(next: any) {
    tab = next;
    all('[data-authtab]').forEach((b) => {
      const on = b.dataset.authtab === tab;
      b.classList.toggle('on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
      if (b.dataset.authtab === 'signup') b.disabled = !!account;
    });
    /* One rule for every element that belongs to a single tab, so a new
       sign-in-only control cannot silently show up while signing up. */
    all('[data-only]').forEach((n) => {
      n.hidden = n.dataset.only !== tab;
    });
    $('authh').textContent = tab === 'signup' ? 'Create your account' : 'Welcome back';
    $('authsub').textContent = tab === 'signup'
      ? 'One account on this device, so your level and certificate have a name on them.'
      : 'Sign in to keep your level, your certificate and your place in the stories.';
    $('authsubmit').textContent = tab === 'signup' ? 'Create account' : 'Sign in';
    $('authpass').setAttribute('autocomplete', tab === 'signup' ? 'new-password' : 'current-password');
    const meter = $('authmeter');
    if (meter) meter.hidden = tab !== 'signup';
    paintStrength();
    error('');
  }

  /* The meter is the rule, drawn: same function the submit path calls, so the
     bar cannot say "strong" about something the button will refuse. */
  function paintRulesInto(id: any, res: any) {
    const list = $(id);
    if (!list) return;
    list.innerHTML = RULES.map(([key, text]) =>
      '<li class="authrule' + (res.rules[key] ? ' on' : '') + '">' +
      '<i aria-hidden="true">✓</i>' + text + '</li>').join('');
  }

  function paintStrength() {
    const meter = $('authmeter');
    if (!meter) return;
    const label = $('authlabel');
    const pass = $('authpass') ? $('authpass').value : '';
    const res = strength(pass, $('authuser') ? $('authuser').value : '',
                        $('authname') ? $('authname').value : '');
    meter.dataset.score = String(pass ? res.score : 0);
    paintRulesInto('authrules', res);
    if (!label) return;
    if (!pass) {
      label.innerHTML = '<b>Choose a password</b> — all four rules below have to tick.';
      return;
    }
    label.innerHTML = '<b>' + res.label + ' · ' + res.labelFa + '</b>' +
      '<bdi class="fa" dir="rtl" lang="fa">' +
      (res.ok ? 'خوب است؛ همین را نگه دار.'
              : res.weak ? 'این یکی در فهرست گذرواژه‌های رایج است؛ یکی دیگر بساز.'
              : 'قاعده‌ای که تیک نخورده باقی مانده است.') +
      '</bdi>';
  }

  function error(pair?: any, ok?: any) {
    const box = $('autherr');
    if (!box) return;
    if (!pair) { box.textContent = ''; box.classList.remove('ok'); return; }
    box.classList.toggle('ok', !!ok);
    box.innerHTML = `<div>${pair[0]}</div><div dir="rtl" lang="fa">${pair[1]}</div>`;
  }

  function show(nextTab: any, expired: any) {
    account = read(ACCOUNT, null) || account;
    $('auth').hidden = false;
    /* The plan card sits above everything and would cover the form: it steps
       behind the gate the moment the gate opens. */
    ports.home()?.behindGate?.(true);
    $('authexpired').hidden = !expired;
    setTab(account ? (nextTab || 'signin') : 'signup');
    $('authname').value = account ? account.name : '';
    $('authuser').value = account ? account.user : '';
    if ($('authemail')) $('authemail').value = account && account.email ? account.email : '';
    if ($('authage')) {
      $('authage').value = account && account.age != null ? String(account.age) : '';
    }
    setTimeout(() => {
      const target = tab === 'signup' ? $('authname') : $('authuser');
      if (target) target.focus({preventScroll: true});
    }, 60);
  }

  function hide() {
    $('auth').hidden = true;
    /* Signed in and inside: the plan withheld at the door can be offered now. */
    ports.home()?.behindGate?.(false);
    $('authpass').value = '';
    if ($('authpass2')) $('authpass2').value = '';
    if ($('authpass')) $('authpass').type = 'password';
    const reveal = $('authreveal');
    if (reveal) { reveal.textContent = 'Show'; reveal.setAttribute('aria-pressed', 'false'); }
    paintStrength();
    error('');
    showReset(false);
  }

  function touch(force: any) {
    if (!session || !isOpen(session, Date.now())) return;
    const now = Date.now();
    if (!force && now - lastTouch < 60000) return;
    lastTouch = now;
    session.seen = now;
    write(SESSION, session);
  }

  /* ---- recovery ---------------------------------------------------------
     A forgotten password on a device-local account has one honest shape: the
     device already holds the account, so ownership is proved by knowing what
     the account is - its username and the address on it - and not by a link.
     The two steps are separated so the new password fields only appear once
     the first answer was right. */
  let resetStep = 0, resetWho: any = null;

  function resetError(pair: any) {
    const box = $('reseterr');
    if (!box) return;
    box.innerHTML = pair
      ? `<div>${pair[0]}</div><div dir="rtl" lang="fa">${pair[1]}</div>` : '';
  }

  function paintReset() {
    const meter = $('resetmeter');
    if (!meter) return;
    const pass = $('resetpass') ? $('resetpass').value : '';
    const res = strength(pass, resetWho ? resetWho.user : '', resetWho ? resetWho.name : '');
    meter.dataset.score = String(pass ? res.score : 0);
    paintRulesInto('resetrules', res);
  }

  function paintResetStep() {
    const second = resetStep === 1;
    ['resetnew', 'resetnew2'].forEach((id) => {
      const el = $(id);
      if (el) el.hidden = !second;
    });
    const meter = $('resetmeter');
    if (meter) meter.hidden = !second;
    ['resetuser', 'resetmail'].forEach((id) => {
      const el = $(id);
      if (el) el.disabled = second;
    });
    const btn = $('resetsubmit');
    if (btn) btn.textContent = second ? 'Set the new password' : 'Continue';
    const head = $('reseth');
    if (head) head.textContent = second ? 'Choose a new password' : 'Reset your password';
    const sub = $('resetsubtext');
    if (sub) {
      sub.textContent = second
        ? 'The four rules are the ones sign-up asks for; the salt is new, so the old hash is gone.'
        : 'Confirm what this device already knows about the account, then choose a new password. ' +
          'Nothing is sent anywhere — there is nowhere to send it.';
    }
    paintReset();
  }

  function showReset(on: any) {
    const box = $('authreset');
    if (!box) return;
    box.hidden = !on;
    $('authform').hidden = !!on;
    const tabs = document.querySelector('.authtabs');
    if (tabs) (tabs as any).hidden = !!on;
    resetStep = 0;
    resetWho = null;
    ['resetuser', 'resetmail', 'resetpass', 'resetpass2'].forEach((id) => {
      const el = $(id);
      if (el) el.value = '';
    });
    resetError(null);
    paintResetStep();
    if (on) {
      const first = $('resetuser');
      if (first) setTimeout(() => first.focus({preventScroll: true}), 40);
    }
  }

  /* Recovery on a connected account asks the server to issue a one-time
     token. In production no token is returned to the page: it is delivered
     out of band by the operator's mail service, so the card says only that
     the request was accepted and never whether the account exists. */
  let resetToken = '';

  async function onlineResetSubmit() {
    resetError(null);
    if (resetStep === 0) {
      const typedUser = String(($('resetuser') || {}).value || '').trim();
      if (!typedUser) {
        resetError(['Enter your username or email.', 'نام کاربری یا ایمیل را وارد کن.']);
        return;
      }
      const go = $('resetsubmit');
      const label = go ? go.textContent : '';
      if (go) { go.disabled = true; go.textContent = 'Working…'; }
      try {
        const data = await cloud().request('/auth/password/forgot', {
          method: 'POST', auth: false, body: {email: typedUser}});
        if (data && data.reset_token) {
          resetToken = data.reset_token;
          resetWho = {user: typedUser, name: typedUser};
          resetStep = 1;
          paintResetStep();
          const next = $('resetpass');
          if (next) setTimeout(() => next.focus({preventScroll: true}), 40);
        } else {
          resetError(['If that account exists, reset instructions have been sent. ' +
                      'Ask an administrator if no email arrives.',
                      'اگر چنین حسابی وجود داشته باشد، راهنمای بازیابی فرستاده شد.']);
        }
      } catch (err: any) {
        resetError(cloudPair(err));
      } finally {
        if (go) { go.disabled = false; go.textContent = label; }
      }
      return;
    }
    const pass = $('resetpass').value;
    const pass2 = $('resetpass2').value;
    const problems = passwordProblems(pass, resetWho ? resetWho.user : '', '');
    if (problems.length) { resetError(problems[0]); return; }
    if (pass !== pass2) {
      resetError(['The two passwords do not match.', 'دو گذرواژه یکسان نیستند.']);
      return;
    }
    const go = $('resetsubmit');
    const label = go ? go.textContent : '';
    if (go) { go.disabled = true; go.textContent = 'Working…'; }
    try {
      await cloud().request('/auth/password/reset', {
        method: 'POST', auth: false,
        body: {token: resetToken, password: pass}});
      resetToken = '';
      showReset(false);
      setTab('signin');
      error(['Password changed. Sign in with the new one.',
             'گذرواژه عوض شد؛ با گذرواژهٔ تازه وارد شو.'], true);
    } catch (err: any) {
      resetError(cloudPair(err));
    } finally {
      if (go) { go.disabled = false; go.textContent = label; }
    }
  }

  async function resetSubmit() {
    if (online()) return onlineResetSubmit();
    resetError(null);
    if (resetStep === 0) {
      const stored = read(ACCOUNT, null);
      if (!stored) {
        resetError(['There is no account on this device to recover.',
                    'روی این دستگاه حسابی برای بازیابی نیست.']);
        return;
      }
      const typedUser = String(($('resetuser') || {}).value || '').trim().toLowerCase();
      if (typedUser !== String(stored.user).toLowerCase()) {
        resetError(['That username is not the one saved here.',
                    'این نام کاربری با نام ذخیره‌شده یکی نیست.']);
        return;
      }
      /* The address, or the name for an account made before an email was
         asked for. Both are things only the owner of the account knows, and
         there is no server here that could verify anything stronger. */
      const typedMail = String(($('resetmail') || {}).value || '').trim().toLowerCase();
      const known = [stored.email, stored.name]
        .map((v) => String(v || '').trim().toLowerCase()).filter(Boolean);
      if (!typedMail || known.indexOf(typedMail) === -1) {
        resetError(['That is not the email on this account.',
                    'این نشانی، ایمیل این حساب نیست.']);
        return;
      }
      resetWho = stored;
      resetStep = 1;
      paintResetStep();
      const next = $('resetpass');
      if (next) setTimeout(() => next.focus({preventScroll: true}), 40);
      return;
    }

    const pass = $('resetpass').value;
    const pass2 = $('resetpass2').value;
    const problems = passwordProblems(pass, resetWho.user, resetWho.name);
    if (problems.length) { resetError(problems[0]); return; }
    if (pass !== pass2) {
      resetError(['The two passwords do not match.', 'دو گذرواژه یکسان نیستند.']);
      return;
    }
    if (!canHash()) {
      resetError(['This browser cannot store a password securely.',
                  'این مرورگر نمی‌تواند گذرواژه را امن نگه دارد.']);
      return;
    }
    const go = $('resetsubmit');
    const label = go ? go.textContent : '';
    if (go) { go.disabled = true; go.textContent = 'Working…'; }
    try {
      /* A new salt as well as a new hash: the old salt is what made the old
         hash checkable, so it does not survive the reset. */
      const salt = newSalt();
      const hash = await derive(pass, salt, ITER);
      const next = Object.assign({}, resetWho, {salt, hash, iter: ITER});
      write(ACCOUNT, next);
      account = next;
      session = {at: Date.now(), seen: Date.now(), user: next.user};
      write(SESSION, session);
      lastTouch = Date.now();
      showReset(false);
      hide();
      document.dispatchEvent(new CustomEvent('fluentify:signed-in', {detail: {name: next.name}}));
      if (document.getElementById('acbody')) paintAccount();
    } catch (err: any) {
      console.error('reset:', err);
      resetError(['Could not save the new password.',
                  'ذخیرهٔ گذرواژهٔ تازه انجام نشد.']);
    } finally {
      if (go) { go.disabled = false; go.textContent = label; }
    }
  }

  async function submit(e: any) {
    e.preventDefault();
    const submitBtn = $('authsubmit');
    const has = tab === 'signin';
    const fields = {
      name: $('authname').value,
      user: $('authuser').value,
      email: $('authemail') ? $('authemail').value : '',
      pass: $('authpass').value,
      pass2: $('authpass2').value,
      age: $('authage') ? $('authage').value : '',
    };
    const {ok, errors, name, user, email, pass, age} = validate(
      {name: fields.name, user: fields.user, email: fields.email,
       pass: fields.pass, pass2: fields.pass2, age: fields.age}, has);
    if (!ok) { error(errors[0]); return; }

    /* Online first: the server is the authority for a connected account.
       An account created before this server existed is proven with the hash
       already on the device, then moved across once, so nobody loses their
       progress to the migration. */
    if (online()) {
      if (submitBtn.disabled) return;
      submitBtn.disabled = true;
      const onlineLabel = submitBtn.textContent;
      submitBtn.textContent = 'Working…';
      try {
        let who = null;
        if (has) {
          try {
            who = await cloud().login(user, pass);
          } catch (loginErr: any) {
            const stored = read(ACCOUNT, null);
            const legacy = stored && stored.hash && canHash() &&
              stored.user.toLowerCase() === user.toLowerCase() &&
              (await derive(pass, stored.salt, stored.iter || ITER)) === stored.hash;
            if (!legacy) throw loginErr;
            try {
              who = await cloud().register({name: stored.name, username: stored.user,
                email: stored.email, password: pass, age: stored.age});
            } catch (migErr: any) {
              if (migErr.code === 'account_exists') who = await cloud().login(user, pass);
              else throw migErr;
            }
          }
        } else {
          who = await cloud().register({name, username: user, email, password: pass, age});
        }
        /* No password material is written: the account record is what the
           page needs offline, and the refresh credential is an HttpOnly
           cookie (web) or Keystore-protected (Android). */
        account = {name: who.name, user: who.username, email: who.email,
                   age: who.age, band: who.audience === 'kids' ? 'kids' : 'adults',
                   id: who.id, at: new Date().toISOString(), verified: true};
        write(ACCOUNT, account);
        session = {at: Date.now(), seen: Date.now(), user: account.user,
                   server: true, verifiedAt: Date.now()};
        write(SESSION, session);
        lastTouch = Date.now();
        hide();
        experience().onSignedIn();
        document.dispatchEvent(new CustomEvent('fluentify:signed-in', {detail: {name: account.name}}));
        if (document.getElementById('acbody')) paintAccount();
        try { await cloud().syncNow?.(); } catch (syncErr: any) { /* stays queued */ }
      } catch (err: any) {
        console.error('auth:', err);
        error(cloudPair(err));
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = onlineLabel;
      }
      return;
    }

    if (!canHash()) {
      error(['This browser cannot store a password securely. Open Fluentify over https or localhost.',
             'این مرورگر نمی‌تواند گذرواژه را امن نگه دارد. برنامه را روی https یا localhost باز کن.']);
      return;
    }

    submitBtn.disabled = true;
    const label = submitBtn.textContent;
    submitBtn.textContent = 'Working…';
    try {
      if (has) {
        const stored = read(ACCOUNT, null);
        if (!stored) { error(['No account on this device yet. Create one.', 'هنوز حسابی روی این دستگاه نیست. یکی بساز.']); return; }
        if (stored.user.toLowerCase() !== user.toLowerCase()) {
          error(['That username is not the one saved here.', 'این نام کاربری با نام ذخیره‌شده یکی نیست.']);
          return;
        }
        const digest = await derive(pass, stored.salt, stored.iter || ITER);
        if (digest !== stored.hash) {
          error(['Wrong password. Passwords are case-sensitive.', 'گذرواژه نادرست است. گذرواژه به بزرگی و کوچکی حرف حساس است.']);
          return;
        }
        account = stored;
      } else {
        if (read(ACCOUNT, null)) {
          error(['An account already exists on this device. Sign in instead.',
                 'روی این دستگاه حسابی هست. به جای ساختن، وارد شو.']);
          return;
        }
        const salt = newSalt();
        const hash = await derive(pass, salt, ITER);
        /* The band is written beside the age, not derived on every read: the
           account has to open in the same experience on a device that has
           never seen this browser's clock, and a stored answer is what makes
           that true. */
        account = {name, user, email, salt, hash, iter: ITER,
                   age, band: experience().bandFor(age), at: new Date().toISOString()};
        write(ACCOUNT, account);
      }
      session = {at: Date.now(), seen: Date.now(), user: account.user};
      write(SESSION, session);
      lastTouch = Date.now();
      hide();
      experience().onSignedIn();
      document.dispatchEvent(new CustomEvent('fluentify:signed-in', {detail: {name: account.name}}));
      if (document.getElementById('acbody')) paintAccount();
    } catch (err: any) {
      console.error('auth:', err);
      error(['Could not save the account: ' + (err && err.message ? err.message : 'unknown error'),
             'ذخیرهٔ حساب انجام نشد.']);
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = label;
    }
  }

  function signOut() {
    if (online()) { try { cloud().logout(); } catch (e: any) { /* local sign-out still happens */ } }
    drop(SESSION);
    session = null;
    /* No session, no experience: the kids class comes off with the account it
       belonged to, so the sign-in card is never drawn in a child's palette. */
    experience().paint();
    show('signin', false);
  }

  /* ---- the account panel ------------------------------------------------
     A profile is read before it is edited, so the panel opens on who the
     learner is and what the time in the app has bought, and everything that
     changes something sits below it: the face, the badges, the password, the
     appearance, then the session facts and the two doors out. */

  const ICONS: Record<string, string> = {
    seed: '<path d="M12 20.4V10"/><path d="M12 10C9.2 10 7 8.2 6.4 5.4 9.2 5 11.4 6.8 12 10Z"/><path d="M12 12.6c2.8 0 5-1.8 5.6-4.6-2.8.4-5 2.2-5.6 4.6Z"/>',
    clock: '<circle cx="12" cy="12" r="8.4"/><path d="M12 7.6V12l3 1.9"/>',
    moon: '<path d="M20 14.2A8.2 8.2 0 0 1 9.8 4a8.4 8.4 0 1 0 10.2 10.2Z"/>',
    flame: '<path d="M12 3.6c3.2 2.9 4.9 5.4 4.9 8.1a4.9 4.9 0 0 1-9.8 0c0-1.6.6-3.1 1.9-4.6.3 1.2.8 2 1.6 2.4.5-1.9.9-3.8 1.4-5.9Z"/>',
    flag: '<path d="M6.6 20V4.6"/><path d="M6.6 5.4c3.9-1.9 7 1.9 10.8 0v6.9c-3.8 1.9-6.9-1.9-10.8 0Z"/>',
    book: '<path d="M4.6 5.8c2.7-.8 5-.3 7.4 1.1 2.4-1.4 4.7-1.9 7.4-1.1v12c-2.7-.8-5-.3-7.4 1.1-2.4-1.4-4.7-1.9-7.4-1.1Z"/><path d="M12 6.9v12"/>',
    star: '<path d="M12 3.9l2.4 5 5.5.8-4 3.9 1 5.5-4.9-2.6-4.9 2.6 1-5.5-4-3.9 5.5-.8Z"/>',
    medal: '<circle cx="12" cy="14.4" r="4.5"/><path d="M8.7 3.8l1.9 4.8M15.3 3.8l-1.9 4.8"/>',
  };

  /* Says so once, right after the change lands; cleared by the next paint. */
  let passNotice = '';

  function fmtDur(sec: any) {
    const m = Math.round((sec || 0) / 60);
    if (m < 60) return m + 'm';
    const h = Math.floor(m / 60), r = m % 60;
    return r ? h + 'h ' + r + 'm' : h + 'h';
  }

  function savedWords() {
    try {
      const raw = localStorage.getItem('fluentify.review');
      const list = raw ? JSON.parse(raw) : [];
      return Array.isArray(list) ? list.length : 0;
    } catch (e: any) { return 0; }
  }

  /* The whole report of the last level check, not only its band: the account
     is where a learner reads what that sitting actually produced. */
  function levelResult() {
    try {
      const raw = localStorage.getItem('fluentify.level.v2.result');
      const r = raw ? JSON.parse(raw) : null;
      return r && r.overall ? r : null;
    } catch (e: any) { return null; }
  }

  function levelBand() {
    const r = levelResult();
    return r ? String(r.overall) : '';
  }

  const SKILL_LABEL: Record<string, string> = {
    grammar: 'Grammar', vocabulary: 'Vocabulary', reading: 'Reading',
    listening: 'Listening', writing: 'Writing', speaking: 'Speaking',
  };

  /* Every badge is a number this device already keeps, never a reward for
     pressing a button: minutes studied, days in a row, words saved, and the
     band the assessment last reported. A badge that cannot be reached by
     learning would be decoration. */
  function achievements(stats: any) {
    const words = savedWords();
    const band = levelBand();
    const rank: Record<string, number> = {'Pre-A1': 0, A1: 1, A2: 2, B1: 3, B2: 4, C1: 5};
    return [
      {icon: 'seed',  en: 'First five minutes', fa: 'نخستین پنج دقیقه', got: stats.total, goal: 300, time: true},
      {icon: 'clock', en: 'One hour studied', fa: 'یک ساعت مطالعه', got: stats.total, goal: 3600, time: true},
      {icon: 'moon',  en: 'Five hours studied', fa: 'پنج ساعت مطالعه', got: stats.total, goal: 18000, time: true},
      {icon: 'flame', en: 'Three days running', fa: 'سه روز پیاپی', got: stats.streak, goal: 3},
      {icon: 'flag',  en: 'A week of habit', fa: 'یک هفته پیوستگی', got: stats.streak, goal: 7},
      {icon: 'book',  en: '25 words saved', fa: '۲۵ واژهٔ ذخیره‌شده', got: words, goal: 25},
      {icon: 'star',  en: 'Level checked', fa: 'سنجش سطح', got: band ? 1 : 0, goal: 1},
      {icon: 'medal', en: 'Reached B1', fa: 'رسیدن به B1', got: rank[band] || 0, goal: 3},
    ];
  }

  function badgeHTML(a: any) {
    const done = a.got >= a.goal;
    const got = Math.min(a.got, a.goal);
    const pct = Math.max(0, Math.min(100, Math.round((got / a.goal) * 100)));
    const now = a.time ? fmtDur(got) : String(got);
    const goal = a.time ? fmtDur(a.goal) : String(a.goal);
    const foot = done
      ? '<span class="ac-earned">Earned</span>'
      : `<span class="ac-prog"><i style="width:${pct}%"></i></span><span class="ac-pct">${now} / ${goal}</span>`;
    return `<div class="ac-badge${done ? ' on' : ''}">
      <svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[a.icon] || ''}</svg>
      <div><b>${a.en}</b><i lang="fa" dir="rtl">${a.fa}</i>${foot}</div></div>`;
  }

  /* The age the experience was chosen from, stated plainly - and, for an
     account made before the question existed, the one control that asks it.
     The same record is edited either way: the gate never makes an account. */
  /* Which of the two rooms this account opens into. The band has been on the
     account since the gate started asking for an age, but this is the first
     place it is something the learner can change afterwards - a parent handing
     the tablet over, or an adult who signed up in the child's room. */
  function versionBlock(account: any) {
    const now = experience().current() || experience().bandFor(experience().cleanAge(account.age)) || '';
    const rooms = [
      ['kids', '🧸', 'Fluentify Kids', 'کودکان', 'Big tiles, colours and games'],
      ['adults', '🎓', 'Fluentify', 'بزرگسالان', 'The full course, chat and review'],
    ];
    return '<div class="ac-block">' +
      '<div class="ac-blockh"><b>Fluentify version — نسخه</b><small>switch any time</small></div>' +
      '<div class="ac-versions" role="group" aria-label="Fluentify version">' +
      rooms.map(([id, ico, en, faText, note]) =>
        '<button type="button" class="ac-ver" data-ac="band" data-band="' + id + '" ' +
        'aria-pressed="' + (now === id ? 'true' : 'false') + '">' +
        '<span class="ac-ver-ico" aria-hidden="true">' + ico + '</span>' +
        '<b>' + en + '</b>' +
        '<i dir="rtl" lang="fa">' + faText + '</i>' +
        '<small>' + note + '</small>' +
        '<span class="ac-ver-tag">Now</span>' +
        '</button>').join('') +
      '</div></div>';
  }

  /* The one switch in the app that changes the shell rather than a setting:
     the band is written, Experience repaints the page in place, and the panel
     is redrawn so the room that is now open says so. A child's room lands on
     its own home page - the account panel closes behind it - and an adult's
     room leaves the panel where it is, now reading "Fluentify". */
  /* A room is not a theme.

     Everything the shell builds at start-up is built for the band that was
     active at load: the chat's opening line is chosen once, its starter chips
     are rendered once, the toolbar labels are chosen once. Flipping the class
     underneath all of that left the other version's chat room on screen - an
     adult reading "Hi! I am Fluentify, your English friend" and a child's
     starter chips, which is exactly the bug this switch produced. So a switch
     is a new document: the chosen room is written to the account, the screen
     says what is happening, and the app comes back through its loading page
     in that room, with every section built for it from the first line. */
  /* The switch's own loading screen, drawn over the page it is leaving.
     The adult one is a sentence and a spinner. A child's is the loading page
     in miniature - her face, three hopping letters, both languages, a rainbow
     bar - because the thing being handed over is a room, and a child should
     see the room arriving rather than a white rectangle. The body takes the
     target room's class first, so the palette this screen uses already exists
     and the page underneath has nothing left to swap. */
  function restart(chosen: any) {
    const kids = chosen === 'kids';
    document.body.classList.toggle('kids', kids);
    const old = document.getElementById('krestart');
    if (old && old.parentNode) (old.parentNode as Node).removeChild(old);
    const screen = document.createElement('div');
    screen.id = 'krestart';
    screen.className = 'krestart' + (kids ? ' kid' : '');
    screen.setAttribute('role', 'status');
    screen.setAttribute('aria-live', 'polite');
    screen.innerHTML = kids
      ? '<div class="kr-card">' +
        '<div class="kr-fox"><img src="brand/kids-fox-face.svg" alt="" width="92" height="92"></div>' +
        '<div class="kr-letters" aria-hidden="true"><i>A</i><i>B</i><i>C</i></div>' +
        '<b>Loading…</b>' +
        '<span dir="rtl" lang="fa">در حال بارگذاری…</span>' +
        '<div class="kr-bar" aria-hidden="true"><i></i></div>' +
        '</div>'
      : '<div class="kr-card">' +
        '<div class="kr-spin" aria-hidden="true"></div>' +
        '<b>Loading…</b>' +
        '<span dir="rtl" lang="fa">در حال بارگذاری…</span>' +
        '</div>';
    document.body.appendChild(screen);
    try { ports.speech()?.stop(); } catch (e: any) { /* no voice */ }
    try { if (window.speechSynthesis) speechSynthesis.cancel(); } catch (e: any) { /* no voice */ }
    setTimeout(() => {
      try { location.reload(); } catch (e: any) { /* a frame that refuses to reload */ }
    }, kids ? 1100 : 700);
  }

  function switchBand(next: any) {
    const before = experience().current();
    if (!experience().setBand(next)) return;
    if (experience().current() === before) { paintAccount(); return; }
    restart(experience().current());
  }

  function ageRow(account: any) {
    const age = experience().cleanAge(account.age);
    if (age == null) {
      return '<button class="lv-btn" data-ac="age" type="button" ' +
        'style="margin-top:6px">Add your age — سنت را بنویس</button>';
    }
    const kids = account.band === 'kids' ||
      (account.band == null && age < experience().kidsUnder());
    return '<span class="ac-mail">Age ' + age + ' · ' +
      (kids ? 'Fluentify Kids — کودکان' : 'Fluentify — کامل') + '</span>';
  }

  /* Which face of the account panel is showing. Adults only have one; a child
     gets the simple page until a grown-up opens the full one, and the flag is
     reset every time the panel is opened so it always starts simple. */
  let acFull = false;

  function paintAccount(opts?: any) {
    const body = $('acbody');
    if (!body) return;
    if (opts && typeof opts.full === 'boolean') acFull = opts.full;
    const kidApi = kids();
    if (experience().kids() && !acFull && kidApi) {
      kidApi.me();
      return;
    }
    body.className = '';
    /* Repainting replaces every node in the panel, and a replaced panel starts
       at its top: picking a face three rows down threw the learner back to the
       name they had already read. Where the panel was standing is part of what
       the panel showed. */
    const panel = document.getElementById('acpanel');
    const keep = panel ? panel.scrollTop : 0;
    account = read(ACCOUNT, null) || account;
    session = read(SESSION, null) || session;
    if (!account) {
      body.innerHTML = `<p class="lv-sub">No account on this device.</p>
        <div class="ac-actions"><button class="lv-btn" data-ac="open">Create one</button></div>`;
      return;
    }
    const stats = study().stats();
    const band = levelBand();
    const face = faces().current();
    const left = sessionLeft(session, Date.now());
    const days = Math.ceil(left / DAY);
    const signed = session ? new Date(session.seen) : null;
    const peak = Math.max(60, ...stats.week.map((d: any) => d.sec));
    const LETTERS = ['S', 'M', 'T', 'W', 'T', 'F', 'S'];
    const week = stats.week.map((d: any) => {
      const h = Math.max(4, Math.round((d.sec / peak) * 100));
      return `<div class="ac-bar${d.sec >= 60 ? ' on' : ''}" title="${fmtDur(d.sec)}">` +
        `<i style="height:${h}%"></i><span>${LETTERS[d.day]}</span></div>`;
    }).join('');
    const badges = achievements(stats);
    const earned = badges.filter((a) => a.got >= a.goal).length;
    const faceList = faces().list;
    const tiles = Object.keys(faceList).map((id) =>
      `<button class="ac-av${id === face ? ' on' : ''}" type="button" data-avatar="${id}" ` +
      `aria-pressed="${id === face}">${faces().svg(id)}<b>${faceList[id]?.en ?? ''}</b>` +
      `<i lang="fa" dir="rtl">${faceList[id]?.fa ?? ''}</i></button>`).join('');
    const level = levelResult();
    const joined = new Date(account.at).toLocaleDateString('en-US',
      {day: 'numeric', month: 'short', year: 'numeric'});
    const perDay = stats.activeDays ? Math.round(stats.total / stats.activeDays) : 0;
    const age = experience().cleanAge(account.age);
    const skills = level && level.skills
      ? Object.keys(level.skills).map((k) =>
          `<span class="ac-skill">${SKILL_LABEL[k] || k} ` +
          `<b>${esc(level.skills[k].band || '—')}</b></span>`).join('')
      : '';

    body.innerHTML = `
      <section class="ac-hero">
        <div class="ac-face" data-ac="avatar-focus" role="img" aria-label="${faceList[face]?.en ?? ''}">
          ${faces().svg(face)}</div>
        <div class="ac-heroid">
          <p class="ac-name">${esc(account.name)}</p>
          <p class="ac-user">@${esc(account.user)}</p>
          <span class="ac-mail">${esc(account.email || 'no email on this account')}</span>
          <div class="ac-tags">
            <span class="ac-tag">${esc(band || 'Level not set')}</span>
            <span class="ac-tag plain">${experience().kids() ? 'Fluentify Kids' : 'Fluentify — full course'}</span>
            <span class="ac-tag plain">Since ${joined}</span>
          </div>
          ${ageRow(account)}
        </div>
      </section>

      <div class="ac-stats">
        <div class="ac-stat"><b>${fmtDur(stats.total)}</b><span>Studied<span class="fa" dir="rtl" lang="fa">مطالعه</span></span></div>
        <div class="ac-stat"><b>${fmtDur(stats.today)}</b><span>Today<span class="fa" dir="rtl" lang="fa">امروز</span></span></div>
        <div class="ac-stat"><b>${stats.streak}</b><span>Day streak<span class="fa" dir="rtl" lang="fa">روز پیاپی</span></span></div>
        <div class="ac-stat"><b>${esc(band || '—')}</b><span>Level<span class="fa" dir="rtl" lang="fa">سطح</span></span></div>
      </div>
      <div class="ac-week" aria-label="The last seven days">${week}</div>

      <div class="ac-block">
        <div class="ac-blockh"><b>Study record — کارنامه</b><small>on this device</small></div>
        <div class="ac-facts">
          <div class="ac-fact"><span>Time studied</span><b>${fmtDur(stats.total)}</b></div>
          <div class="ac-fact"><span>Days studied</span><b>${stats.activeDays}</b></div>
          <div class="ac-fact"><span>Daily average</span><b>${fmtDur(perDay)}</b></div>
          <div class="ac-fact"><span>Best day</span><b>${fmtDur(stats.best)}</b></div>
          <div class="ac-fact"><span>Words in review</span><b>${savedWords()}</b></div>
          <div class="ac-fact"><span>Achievements</span><b>${earned} / ${badges.length}</b></div>
        </div>
      </div>

      <div class="ac-block">
        <div class="ac-blockh"><b>Last assessment — سنجش سطح</b>
          <small>${level ? new Date(level.at).toLocaleDateString('en-US', {day: 'numeric', month: 'short', year: 'numeric'}) : 'not taken yet'}</small></div>
        ${level ? `<div class="ac-band">
          <div class="ac-bandlvl"><b>${esc(level.overall)}</b><span>CEFR</span></div>
          <div class="ac-bandbody">
            <div class="ac-bandbar"><i style="width:${Math.max(0, Math.min(100, level.share || 0))}%"></i></div>
            <div class="ac-bandrow"><span>${level.share || 0}% score</span>
              <span>${level.questions || 0} of ${level.paper || 0} answered</span></div>
            ${skills ? `<div class="ac-skills">${skills}</div>` : ''}
          </div>
        </div>` : `<p class="ac-none">No level check on this device yet.</p>`}
      </div>

      <div class="ac-block">
        <div class="ac-blockh"><b>Achievements — دستاوردها</b><small>${earned} of ${badges.length}</small></div>
        <div class="ac-badges">${badges.map(badgeHTML).join('')}</div>
      </div>

      <div class="ac-block">
        <div class="ac-blockh"><b>What keeps slipping — اشتباه‌های تکرارشده</b>
          <small>${errors().total(errors().read())} misses</small></div>
        <div id="acslip">${slip().html()}</div>
      </div>

      <div class="ac-block">
        <div class="ac-blockh"><b>Avatar — نمایه</b><small>${faceList[face]?.en ?? ''}</small></div>
        <div class="ac-avatars">${tiles}</div>
      </div>

      ${experience().kids() ? `<div class="ac-block">
        <div class="ac-blockh"><b>Calm mode — حرکت کمتر</b><small>less motion</small></div>
        <button type="button" class="lv-btn ghost ac-calm" data-ac="calm"
                aria-pressed="${anim().calm() ? 'true' : 'false'}">Calm mode — حرکت کمتر</button>
      </div>` : ''}

      ${versionBlock(account)}

      <div class="ac-block">
        <div class="ac-blockh"><b>Identity — هویت</b><small>as shown on the certificate</small></div>
        <div class="ac-facts">
          <div class="ac-fact"><span>Username</span><b>@${esc(account.user)}</b></div>
          <div class="ac-fact"><span>Member since</span><b>${joined}</b></div>
          <div class="ac-fact"><span>Email</span><b>${esc(account.email || '—')}</b></div>
          <div class="ac-fact"><span>Age</span><b>${age == null ? '—' : age}</b></div>
        </div>
        <label class="authfield" style="margin-top:10px">
          <span>Name on the certificate — نام روی گواهی</span>
          <input id="acname" type="text" maxlength="60" value="${esc(account.name)}"></label>
        <div class="ac-actions" style="margin-top:9px">
          <button class="lv-btn" data-ac="save">Save name</button>
        </div>
      </div>

      <div class="ac-block">
        <div class="ac-blockh"><b>Password — گذرواژه</b><small>the same four rules as sign-up</small></div>
        <form class="ac-pass" id="acpass" autocomplete="off">
          <label class="authfield"><span>Current password — گذرواژهٔ کنونی</span>
            <input id="acpass0" type="password" data-secret autocomplete="current-password"></label>
          <label class="authfield"><span>New password — گذرواژهٔ تازه</span>
            <input id="acpass1" type="password" data-secret autocomplete="new-password"></label>
          <div class="authrules" id="acpassrules" aria-live="polite"></div>
          <label class="authfield"><span>Repeat the new password — تکرار گذرواژهٔ تازه</span>
            <input id="acpass2" type="password" data-secret autocomplete="new-password"></label>
          <div class="ac-actions"><button class="lv-btn" type="submit">Change password</button></div>
          <p class="ac-passerr" id="acpasserr" role="alert" hidden></p>
          ${passNotice ? `<p class="ac-ok">${passNotice}</p>` : ''}
        </form>
      </div>

      <div class="ac-block">
        <div class="ac-blockh"><b>Session — نشست</b>
          <small>${left > 0 ? `${days} day${days === 1 ? '' : 's'} left` : 'expired'}</small></div>
        <div class="ac-facts">
          <div class="ac-fact"><span>Status</span><b>${left > 0 ? 'Open' : 'Expired'}</b></div>
          <div class="ac-fact"><span>Last used</span><b>${signed ? signed.toLocaleString('en-US', {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'}) : '—'}</b></div>
          <div class="ac-fact"><span>Length</span><b>7 days</b></div>
          <div class="ac-fact"><span>Storage</span><b>${online() && session && session.server ? 'Server + this device' : 'This device only'}</b></div>
        </div>
        <div class="ac-actions" style="margin-top:10px">
          <button class="lv-btn ghost" data-ac="signout">Sign out</button>
        </div>
      </div>`;
    if (experience().kids()) {
      /* The grown-up page is a detour, not a destination: one control at the
         top takes the child straight back to their own page. */
      const back = document.createElement('button');
      back.type = 'button';
      back.className = 'lv-btn ghost ac-kidback';
      back.textContent = '← Back to my page — برگشت به صفحهٔ من';
      back.onclick = () => paintAccount({full: false});
      body.prepend(back);
      const h = document.querySelector('#acpanel h3');
      if (h) {
        h.textContent = 'Grown-ups — ';
        const bdi = document.createElement('bdi');
        bdi.className = 'fa';
        bdi.lang = 'fa';
        bdi.dir = 'rtl';
        bdi.textContent = 'برای بزرگ‌ترها';
        h.appendChild(bdi);
      }
    }
    theme().paint();
    if (panel && keep) panel.scrollTop = keep;
  }

  /* ---- changing the password from inside the panel -----------------------
     The same rule set as the gate, a fresh salt, and the current password
     asked for first: an unlocked phone should not be enough to lock its owner
     out of their own account. */
  function passError(pair: any) {
    const box = $('acpasserr');
    if (!box) return;
    box.hidden = !pair;
    box.innerHTML = pair
      ? `<div>${pair[0]}</div><div dir="rtl" lang="fa">${pair[1]}</div>` : '';
  }

  async function changePassword() {
    const cur = $('acpass0') ? $('acpass0').value : '';
    const next = $('acpass1') ? $('acpass1').value : '';
    const again = $('acpass2') ? $('acpass2').value : '';
    const stored = read(ACCOUNT, null);
    if (!stored) return;
    passError(null);
    if (online()) {
      const problems = passwordProblems(next, stored.user, stored.name);
      if (!cur) {
        passError(['Type the password you are using now.', 'گذرواژهٔ کنونی را بنویسید.']);
        return;
      }
      if (problems.length) { passError(problems[0]); return; }
      if (next !== again) {
        passError(['The two new passwords do not match.', 'دو گذرواژهٔ تازه یکی نیستند.']);
        return;
      }
      try {
        await cloud().request('/me/password', {method: 'POST',
          body: {current_password: cur, new_password: next}});
        passNotice = 'Password changed — گذرواژه عوض شد.';
        paintAccount();
        passNotice = '';
      } catch (err: any) {
        passError(cloudPair(err));
      }
      return;
    }
    if (!canHash()) {
      passError(['This browser cannot hash a password, so nothing was changed.',
                 'این مرورگر نمی‌تواند گذرواژه را ذخیره کند؛ چیزی تغییر نکرد.']);
      return;
    }
    if (!cur) {
      passError(['Type the password you are using now.', 'گذرواژهٔ کنونی را بنویسید.']);
      return;
    }
    const digest = await derive(cur, stored.salt, stored.iter || ITER);
    if (digest !== stored.hash) {
      passError(['That is not the current password.', 'این گذرواژهٔ کنونی نیست.']);
      return;
    }
    const problems = passwordProblems(next, stored.user, stored.name);
    if (problems.length) { passError(problems[0]); return; }
    if (next !== again) {
      passError(['The two new passwords do not match.', 'دو گذرواژهٔ تازه یکی نیستند.']);
      return;
    }
    const salt = newSalt();
    const hash = await derive(next, salt, ITER);
    write(ACCOUNT, Object.assign({}, stored, {salt, hash, iter: ITER}));
    account = read(ACCOUNT, null);
    passNotice = 'Password changed — گذرواژه عوض شد.';
    paintAccount();
    passNotice = '';
  }

  function bind() {
    const overlay = $('auth');
    if (!overlay || overlay.dataset.ready) return;
    overlay.dataset.ready = '1';
    $('authform').addEventListener('submit', submit);
    ['authpass', 'authpass2', 'authuser', 'authname', 'authemail'].forEach((id) => {
      const el = $(id);
      if (el) el.addEventListener('input', paintStrength);
    });
    /* A password is typed, never carried in from a clipboard and never carried
       out: paste, cut, copy, drop and the context menu are all refused on the
       secret fields, and the CSS keeps the text from being swept as well.
       preventDefault() rather than return false, so the listener stays passive
       where the browser allows it. */
    /* Delegated to the document and listened for on the way down, because the
       password fields in the account panel are painted long after this runs: a
       per-field binding made at boot would have left those three fields happy
       to accept a paste. */
    ['paste', 'cut', 'copy', 'drop', 'dragover', 'contextmenu'].forEach((evt: any) =>
      document.addEventListener(evt, (e: any) => {
        const field = e.target && e.target.closest ? e.target.closest('[data-secret]') : null;
        if (field) e.preventDefault();
      }, true));
    const reveal = $('authreveal');
    if (reveal) {
      reveal.addEventListener('click', () => {
        const box = $('authpass');
        const showing = box.type === 'text';
        box.type = showing ? 'password' : 'text';
        reveal.textContent = showing ? 'Show' : 'Hide';
        reveal.setAttribute('aria-pressed', showing ? 'false' : 'true');
        reveal.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
      });
    }
    /* Recovery is a second face of the same card, so it is bound here rather
       than as a modal of its own. */
    const resetOpen = $('resetopen');
    if (resetOpen) resetOpen.addEventListener('click', () => showReset(true));
    const resetBack = $('resetback');
    if (resetBack) resetBack.addEventListener('click', () => { showReset(false); setTab('signin'); });
    const resetGo = $('resetsubmit');
    if (resetGo) resetGo.addEventListener('click', resetSubmit);
    ['resetpass', 'resetpass2'].forEach((id) => {
      const el = $(id);
      if (el) el.addEventListener('input', paintReset);
    });
    const resetReveal = $('resetreveal');
    if (resetReveal) {
      resetReveal.addEventListener('click', () => {
        const box = $('resetpass');
        const showing = box.type === 'text';
        box.type = showing ? 'password' : 'text';
        resetReveal.textContent = showing ? 'Show' : 'Hide';
        resetReveal.setAttribute('aria-pressed', showing ? 'false' : 'true');
        resetReveal.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
      });
    }
    all('[data-authtab]').forEach((b) => {
      b.addEventListener('click', () => { if (!b.disabled) setTab(b.dataset.authtab); });
    });
    /* Delegated, because paintAccount() replaces the panel's markup: binding
       the buttons once at boot bound the ones that were about to be thrown
       away, and every action in the account panel was silently dead.

       Delegated to the *document* and filtered by ancestor rather than bound
       to #acbody itself: the kids shell rewrites the panels when the band
       changes, which replaces that node, and a listener on the old one went
       with it - the version switch rendered perfectly and did nothing. The
       guard is the same one the panel used to give for free. */
    {
      const inAccount = (node: any) => !!(node && node.closest && node.closest('#acbody'));
      document.addEventListener('click', (e: any) => {
        if (!inAccount(e.target)) return;
        const accountBody = $('acbody');
        /* .ac-av as well as the attribute: the avatar skin is also written
           onto <html data-avatar="...">, which is an ancestor of every node on
           the page - so the bare attribute selector matched the whole
           document and swallowed every other action in this panel. */
        const face = e.target.closest('.ac-av[data-avatar]');
        if (face) {
          const id = face.dataset.avatar;
          if (id && faces().list[id]) {
            try { localStorage.setItem(faces().key, id); } catch (err: any) { /* private */ }
            faces().choose(id);
            paintAccount();
          }
          return;
        }
        const b = e.target.closest('[data-ac]');
        if (!b) return;
        const act = b.dataset.ac;
        if (act === 'avatar-focus') {
          const pick = accountBody && (accountBody.querySelector('.ac-av.on') || accountBody.querySelector('.ac-av'));
          if (pick) {
            pick.scrollIntoView({block: 'nearest'});
            pick.focus({preventScroll: true});
          }
        }
        else if (act === 'signout') signOut();
        else if (act === 'open') show('signup', false);
        else if (act === 'age') experience().askAge();
        else if (act === 'band') switchBand(b.dataset.band);
        else if (act === 'calm') { anim().toggle(); paintAccount(); }
        else if (act === 'save') {
          const input = $('acname');
          const name = input.value.trim().replace(/\s+/g, ' ');
          if (name.length < 2) { input.focus(); return; }
          account = read(ACCOUNT, null);
          account.name = name;
          write(ACCOUNT, account);
          if (online()) {
            cloud().request('/me', {method: 'PATCH', body: {name}})
              .catch((err) => console.warn('profile name was kept locally:', err && err.code));
          }
          paintAccount();
        }
      });
      /* The password form is replaced on every paint, so its input and submit
         are delegated to the panel rather than bound to the fields. */
      document.addEventListener('input', (e: any) => {
        if (!inAccount(e.target) || !e.target || e.target.id !== 'acpass1') return;
        const acc = read(ACCOUNT, null);
        const res = strength(e.target.value, acc ? acc.user : '', acc ? acc.name : '');
        paintRulesInto('acpassrules', res);
        passError(null);
      });
      document.addEventListener('submit', (e: any) => {
        if (!inAccount(e.target) || !e.target || e.target.id !== 'acpass') return;
        e.preventDefault();
        changePassword();
      });
    }
    /* The session clock is "seven days since you last used it", so use counts:
       a tap, a key, a panel opened, the tab coming back into view. */
    ['pointerdown', 'keydown'].forEach((evt: any) =>
      document.addEventListener(evt, () => touch(false), {passive: true}));
    document.addEventListener('visibilitychange', () => { if (!document.hidden) touch(true); });
    window.addEventListener('pagehide', () => touch(true));
    setInterval(() => {
      if (!session) return;
      if (!isOpen(session, Date.now())) {
        session = null;
        drop(SESSION);
        if ($('auth').hidden) show('signin', true);
      }
    }, 30000);
  }

  function init() {
    bind();
    /* A successful server call is what renews the offline grace boundary; the
       local clock alone can never do it. */
    document.addEventListener('fluentify:net', (e: any) => {
      const live = read(SESSION, null);
      if (live && live.server && e.detail && e.detail.status === 'online') {
        live.verifiedAt = Date.now();
        write(SESSION, live);
        session = live;
      }
    });
    /* Any restart this document asked for has been honoured by the time we
       are here again, so the guard is cleared before it can block a later,
       genuine switch. */
    try { sessionStorage.removeItem('fluentify.switching'); } catch (e: any) { /* private */ }
    account = read(ACCOUNT, null);
    session = read(SESSION, null);
    if (!account) { show('signup', false); return; }
    if (!isOpen(session, Date.now())) { show('signin', !!session); return; }
    hide();
    touch(true);
    /* The band is applied here, before the loader lifts: an adult sees the
       page they have always seen, a child sees the kids layer, and an account
       from before the age question is asked once. */
    experience().sync();
  }


  return {
    init, touch, paintAccount, signOut,
    sessionLeft, isOpen, validate, strength, MIN_PASS,
    emailProblem, ruleCheck, RULES, SPECIAL,
    passwordProblems,
    profile: () => read(ACCOUNT, null),
    signedIn: () => isOpen(read(SESSION, null), Date.now()),
  };
}
