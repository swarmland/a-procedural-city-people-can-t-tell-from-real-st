const byId = id => document.getElementById(id);
const buttons = [...document.querySelectorAll('button')];
const invitation = byId("invitation");
let trialToken;
async function api(path, data) {
  const options = data ? {method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data)} : {};
  const response = await fetch(path, options);
  if (!response.ok) {
    const error = new Error('Request failed');
    error.status = response.status;
    throw error;
  }
  return response.json();
}
async function show(state) {
  for (const section of ['start','trial','done']) byId(section).hidden = section !== state.stage;
  if (state.stage === 'trial') {
    trialToken = state.token;
    byId('progress').textContent = 'Trial ' + state.number + ' of ' + state.total;
    byId('street').src = state.image;
    await byId('street').decode();
    if (byId('results')) byId('results').hidden = true;
    return;
  }
  if (state.stage === 'done') {
    byId('score').textContent = 'You identified ' + state.correct + ' of ' + state.total + ' street views correctly.';
    byId('done').querySelector('h1').focus();
  }
  if (!byId('results') || (invitation && state.stage !== 'done')) return;
  const result = await api('/results');
  byId('results').hidden = false;
  byId('aggregate').textContent = result.sessions
    ? result.correct + ' correct guesses in ' + result.trials + ' trials (' + (100*result.accuracy).toFixed(1) + '%), across ' + result.sessions + (result.sessions === 1 ? ' completed session.' : ' completed sessions.')
    : 'Awaiting the first completed session.';
  const breakdown = byId('breakdown');
  breakdown.hidden = state.stage !== 'done' || !result.sessions;
  if (!breakdown.hidden) {
    const {photo, generated} = result.by_class;
    breakdown.textContent = 'Photographs identified correctly: ' + photo.correct + ' of ' + photo.trials
      + '. Generated views identified correctly: ' + generated.correct + ' of ' + generated.trials + '.';
  }
}
async function update(action, entering = false) {
  buttons.forEach(button => button.disabled = true);
  byId('error').textContent = '';
  try {
    await show(await action());
    buttons.forEach(button => button.disabled = false);
  } catch (error) {
    if (entering && invitation && error.status === 403) {
      byId('error').textContent = 'This invitation could not be used. Check the code or ask the study organizer for help.';
      buttons.forEach(button => button.disabled = false);
      invitation.focus();
      return;
    }
    byId('error').textContent = 'The trial could not be loaded. Reload to resume at your last saved answer.';
  }
}
byId('entry').onsubmit = event => {
  event.preventDefault();
  const payload = {participate:true};
  if (invitation) payload.invitation = invitation.value.trim();
  update(async () => {
    const state = await api('/start', payload);
    if (invitation) invitation.value = '';
    return state;
  }, true);
};
for (const button of document.querySelectorAll('[data-choice]')) {
  button.onclick = () => update(() => api('/answer', {token:trialToken,choice:button.dataset.choice}));
}
update(() => api('/state'));
