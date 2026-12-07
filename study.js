const byId = id => document.getElementById(id);
const choices = [...document.querySelectorAll('[data-choice]')];
const repo = 'https://github.com/swarmland/a-procedural-city-people-can-t-tell-from-real-st';
const deck = await fetch('./deck.json').then(response => {
  if (!response.ok) throw new Error('The study deck is unavailable.');
  return response.json();
}).catch(error => { byId('error').textContent = error.message; });

const cutoff = Date.parse(document.querySelector('time').dateTime);
if (Date.now() >= cutoff) {
  byId('error').textContent = 'The first cohort has closed.';
} else if (deck) {
  const storageKey = 'street-study:' + deck.version;
  const size = deck.images.length;
  let draft;
  try {
    const value = JSON.parse(sessionStorage.getItem(storageKey));
    if (Array.isArray(value?.order) && value.order.length === size
        && new Set(value.order).size === size
        && value.order.every(slot => Number.isInteger(slot) && slot >= 0 && slot < size)
        && Array.isArray(value.answers) && value.answers.length === size
        && value.answers.every(choice => choice === 0 || choice === 1)
        && Number.isInteger(value.index) && value.index >= 0 && value.index <= size) {
      draft = value;
    }
  } catch {
    // The study also works when storage is disabled.
  }
  const order = draft?.order ?? deck.images.map((_, index) => index);
  if (!draft) {
    for (let i = order.length - 1; i > 0; i--) {
      const sample = new Uint32Array(1);
      const bound = i + 1;
      const limit = 2 ** 32 - (2 ** 32 % bound);
      do { crypto.getRandomValues(sample); } while (sample[0] >= limit);
      const j = sample[0] % bound;
      [order[i], order[j]] = [order[j], order[i]];
    }
  }
  const answers = draft ? Uint8Array.from(draft.answers) : new Uint8Array(size);
  let index = draft?.index ?? 0;
  let ballot = index === size && /^[A-Za-z0-9+/]{342}==$/.test(draft?.ballot)
    ? draft.ballot : '';

  function saveDraft() {
    try {
      sessionStorage.setItem(storageKey, JSON.stringify({order, answers: [...answers], index, ballot}));
    } catch {
      // Keep the current trial available when storage is full or disabled.
    }
  }

  let busy = false;
  const enableChoices = enabled => choices.forEach(button => button.disabled = !enabled);

  async function showImage() {
    enableChoices(false);
    byId('progress').textContent = 'Trial ' + (index + 1) + ' of ' + order.length;
    const image = byId('view');
    image.src = deck.images[order[index]];
    await image.decode();
    enableChoices(true);
  }

  async function seal() {
    if (Date.now() >= cutoff) {
      byId('trial').hidden = true;
      byId('error').textContent = 'The first cohort has closed.';
      return;
    }
    if (!ballot) {
      const encodedKey = deck.publicKey.replace(/-----[^-]+-----|\s/g, '');
      const key = await crypto.subtle.importKey(
        'spki', Uint8Array.from(atob(encodedKey), ch => ch.charCodeAt(0)),
        {name: 'RSA-OAEP', hash: 'SHA-256'}, false, ['encrypt']
      );
      const packet = new Uint8Array(34);
      packet.set(new TextEncoder().encode(deck.version), 0);
      packet.set(crypto.getRandomValues(new Uint8Array(8)), 16);
      packet.set(answers, 24);
      const cipher = new Uint8Array(await crypto.subtle.encrypt({name: 'RSA-OAEP'}, key, packet));
      ballot = btoa(String.fromCharCode(...cipher));
      saveDraft();
    }
    const query = new URLSearchParams({
      title: 'Philadelphia street study ballot ' + deck.version,
      body: '<!-- street-study-ballot-v1 -->\n' + ballot
    });
    byId('submit').href = repo + '/issues/new?' + query.toString();
    byId('version').textContent = 'Deck ' + deck.version;
    byId('trial').hidden = true;
    byId('finish').hidden = false;
    byId('finish').querySelector('h1').focus();
  }

  const eligibility = byId('eligible');
  eligibility.addEventListener('change', () => byId('begin').disabled = !eligibility.checked);
  eligibility.disabled = false;
  byId('begin').disabled = !eligibility.checked;
  async function openTrial() {
    byId('intro').hidden = true;
    byId('trial').hidden = false;
    saveDraft();
    try {
      if (index === size) await seal();
      else await showImage();
    } catch {
      byId('error').textContent = 'The study could not load. Reload to try again.';
    }
  }
  byId('begin').addEventListener('click', openTrial, {once: true});
  if (draft) await openTrial();
  for (const button of choices) {
    button.addEventListener('click', async () => {
      if (busy) return;
      busy = true;
      answers[order[index++]] = Number(button.dataset.choice);
      saveDraft();
      enableChoices(false);
      try {
        if (index === order.length) await seal();
        else await showImage();
        busy = false;
      } catch {
        byId('error').textContent = 'The study could not continue. Reload to try again.';
      }
    });
  }
}
