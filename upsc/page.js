{
const $ = id => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const box = (cls, ...kids) => { const node = el('div', null, cls); node.append(...kids); return node; };
const button = (text, cls, run) => { const node = el('button', text, cls); node.type = 'button'; node.addEventListener('click', run); return node; };
const at = text => { const [y, m, d] = text.split('-').map(Number); return new Date(y, m - 1, d); };
const gap = (from, to) => Math.round((to - from) / 864e5);
const iso = date => [date.getFullYear(), date.getMonth() + 1, date.getDate()].map(n => String(n).padStart(2, '0')).join('-');
const nice = (date, weekday = 'long') => date.toLocaleDateString('en-IN', { weekday, day: 'numeric', month: weekday === 'long' ? 'long' : 'short' });
const midnight = () => { const now = new Date(); now.setHours(0, 0, 0, 0); return now; };

const STORE = 'upsc-study';
const START = at('2026-12-28');
const PRELIMS = at('2027-05-23');
const MAINS = at('2027-08-20');
const TASKS = ['Read the news and made short notes', 'Answered the practice questions', 'Wrote the Mains answer', 'Did 30 minutes of CSAT', 'Studied my optional subject', 'Revised yesterday’s work'];

let memory = {};
try { memory = JSON.parse(localStorage.getItem(STORE)) || {}; } catch {}
const keep = () => { try { localStorage.setItem(STORE, JSON.stringify(memory)); } catch {} };
const active = () => { (memory.active ||= {})[iso(midnight())] = 1; keep(); facts(); };

let days = [], plan = [], bank = [], now = 0, quiz = null, filter = 'All', words = '';

const planKey = (weekday, week) => `p${weekday}-${week}`;
const topicKey = day => { const n = gap(START, at(day)); return planKey(n % 7, Math.floor(n / 7) % 21); };
const taskKeys = day => [topicKey(day), ...TASKS.map((_, i) => `${day}-t${i + 1}`)];
const streak = () => {
  const date = midnight();
  if (!memory.active?.[iso(date)]) date.setDate(date.getDate() - 1);
  let count = 0;
  while (memory.active?.[iso(date)]) { count++; date.setDate(date.getDate() - 1); }
  return count;
};
let timer;
const toast = text => { $('toast').textContent = text; clearTimeout(timer); timer = setTimeout(() => { $('toast').textContent = ''; }, 2600); };
const meter = share => { const bar = box('meter', el('i')); bar.firstChild.style.width = `${Math.round(share * 100)}%`; return bar; };

const task = (text, key, after, note) => {
  const label = el('label', null, 'task'), input = el('input'), words = el('span', text);
  input.type = 'checkbox';
  input.checked = !!memory[key];
  if (note) words.append(el('small', note));
  input.addEventListener('change', () => { if (input.checked) memory[key] = true; else delete memory[key]; active(); after?.(input.checked); if (key[0] === 'p') paint(input.closest('#plan') ? 'today' : 'plan'); facts(); });
  label.append(input, words);
  return label;
};

const dayPicker = () => {
  const select = el('select');
  select.setAttribute('aria-label', 'Choose a day');
  select.append(...days.map((d, i) => Object.assign(el('option', nice(at(d.day))), { value: i, selected: i === now })));
  const go = i => { now = i; quiz = null; paint('today', 'news', 'practice'); };
  select.addEventListener('change', () => go(Number(select.value)));
  const older = button('Older', 'btn', () => go(now + 1)), newer = button('Newer', 'btn', () => go(now - 1));
  older.disabled = now >= days.length - 1;
  newer.disabled = !now;
  return box('row days', older, select, newer);
};

const factRow = () => {
  const row = box('facts'), run = streak(), learnt = Object.keys(memory).filter(k => /^p\d/.test(k)).length;
  const right = Object.keys(memory).filter(k => /^b\d/.test(k) && memory[k]).length;
  for (const [value, label] of [[run, run === 1 ? 'day in a row' : 'days in a row'], [learnt, 'of 147 topics studied'], [right, `of ${bank.flat().length} questions right`]]) {
    const fact = el('span');
    fact.append(el('b', value), ` ${label}`);
    row.append(fact);
  }
  return row;
};
const facts = () => document.querySelector('.facts')?.replaceWith(factRow());

const hero = () => {
  const today = midnight(), goal = today <= PRELIMS ? PRELIMS : MAINS, left = Math.max(0, gap(today, goal));
  const hour = new Date().getHours(), number = el('div', left);
  number.id = 'left';
  const text = box('', el('p', hour < 12 ? 'Good morning, future officer' : hour < 17 ? 'Good afternoon, future officer' : 'Good evening, future officer', 'hello'), number, el('p', `${left === 1 ? 'day' : 'days'} to ${goal === PRELIMS ? 'Prelims on 23 May 2027' : 'Mains, from 20 August 2027'}`));
  if (today <= at('2027-02-02')) text.append(el('small', 'Applications are due to run from 13 January to 2 February 2027.'));
  text.append(factRow());
  const dots = el('div'), passed = gap(START, today);
  dots.id = 'dots';
  dots.setAttribute('aria-hidden', 'true');
  for (let i = 0; i < gap(START, PRELIMS); i++) { const dot = el('i', null, i < passed ? 'on' : i === passed ? 'now' : ''); dot.style.setProperty('--n', i); dots.append(dot); }
  const inner = box('in split', text, box('', dots, el('small', 'One bubble for each day up to Prelims')));
  return box('hero', inner);
};

const todayView = () => {
  const d = days[now], keys = taskKeys(d.day);
  const topic = el('section');
  topic.append(el('small', d.subject), el('h2', d.topic));
  if (d.points.length) { const list = el('ul'); list.append(...d.points.map(p => el('li', p))); topic.append(list); }
  topic.append(el('p', `Read: ${d.read}`));
  const row = box('row');
  row.style.marginTop = '16px';
  row.append(button('Start practice', 'btn main', () => { startDaily(); showQuiz(); }));
  topic.append(row);
  const list = el('section'), status = el('p'), bar = box('');
  const count = () => { const done = keys.filter(k => memory[k]).length; status.textContent = `${done} of ${keys.length} done`; bar.replaceChildren(meter(done / keys.length)); return done; };
  const after = on => { if (count() === keys.length && on) toast('Everything done for this day. Well done!'); };
  list.append(el('h2', 'Checklist'), status, bar, ...[`Studied the topic: ${d.topic}`, ...TASKS].map((t, i) => task(t, keys[i], after)));
  count();
  const mains = el('section'), more = el('details'), points = el('ul');
  points.append(...d.mains.points.map(p => el('li', p)));
  more.append(el('summary', 'Show points to include'), points);
  mains.append(el('h2', 'Write one Mains answer'), el('p', d.mains.q), el('small', `${d.mains.paper}, about 250 words in 11 minutes`), more);
  const picker = box('', dayPicker());
  picker.style.paddingTop = '20px';
  return [box('in', picker, box('split', topic, list), mains)];
};

const newsItem = item => {
  const saved = () => (memory.saved || []).some(x => x.url === item.url);
  const article = el('article'), link = el('a', item.title), title = el('h3');
  if (/^https:\/\//.test(item.url)) link.href = item.url;
  link.target = '_blank';
  link.rel = 'noopener';
  title.append(link);
  const text = box('', el('small', `${item.subject}, ${item.papers.join(', ')}`), title);
  if (item.note) text.append(el('p', item.note));
  text.append(el('small', `${item.source}, ${nice(at(item.day), 'short')}`));
  const mark = button(null, 'icon', () => {
    memory.saved = saved() ? memory.saved.filter(x => x.url !== item.url) : [item, ...(memory.saved || [])];
    active();
    mark.setAttribute('aria-pressed', saved());
    toast(saved() ? 'Saved for revision' : 'Removed from saved');
  });
  mark.innerHTML = '<svg viewBox="0 0 24 24"><path d="M6 4h12v16l-6-4-6 4z"/></svg>';
  mark.setAttribute('aria-label', `Save: ${item.title}`);
  mark.setAttribute('aria-pressed', saved());
  article.append(text, mark);
  return article;
};

const newsView = () => {
  const all = days.flatMap(d => d.news.map(n => ({ ...n, day: d.day })));
  const section = el('section'), search = el('input'), chips = box('chips'), list = box('news'), status = el('p', null, 'soft');
  search.type = 'search';
  search.placeholder = 'Search all days';
  search.setAttribute('aria-label', 'Search news from all days');
  search.value = words;
  const fill = () => {
    const text = words.trim().toLowerCase();
    let items = filter === 'Saved' ? memory.saved || [] : text ? all : all.filter(n => n.day === days[now].day);
    if (!['All', 'Saved'].includes(filter)) items = items.filter(n => n.subject === filter);
    if (text) items = items.filter(n => `${n.title} ${n.note} ${n.subject}`.toLowerCase().includes(text));
    status.textContent = items.length ? `${items.length} ${items.length === 1 ? 'story' : 'stories'}${filter === 'Saved' ? ' saved' : text ? ' found' : ` for ${nice(at(days[now].day))}`}` : filter === 'Saved' && !text ? 'Nothing saved yet. Tap the bookmark beside a story to keep it for revision.' : 'No stories match. Try another word or subject.';
    list.replaceChildren(...items.map(newsItem));
    for (const chip of chips.children) chip.setAttribute('aria-pressed', chip.textContent === filter);
  };
  search.addEventListener('input', () => { words = search.value; fill(); });
  chips.append(...['All', 'Saved', ...new Set(all.map(n => n.subject))].map(name => button(name, 'chip', () => { filter = name; fill(); })));
  fill();
  const head = box('row', search);
  head.style.margin = '16px 0 0';
  section.append(el('h2', 'News to know'), head, chips, dayPicker(), status, list);
  return [box('in', section)];
};

const startDaily = () => {
  const d = days[now], items = [...d.mcq, d.csat], keys = [...d.mcq.map((_, i) => `${d.day}-q${i}`), `${d.day}-csat`];
  const next = keys.findIndex(k => memory[k] == null);
  quiz = { title: `${nice(at(d.day), 'short')} practice`, items, keys, picks: keys.map(k => memory[k]), at: next < 0 ? items.length : next, daily: d.day };
};
const shuffle = list => { for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [list[i], list[j]] = [list[j], list[i]]; } return list; };
const startSubject = group => {
  const rank = q => memory[q.key] === false ? 0 : memory[q.key] == null ? 1 : 2;
  const items = shuffle([...bank[group]]).sort((a, b) => rank(a) - rank(b)).slice(0, 10).map(q => {
    const options = shuffle([...q.options]);
    return { ...q, options, answer: options.indexOf(q.options[0]) };
  });
  quiz = { title: plan[group].subject, items: shuffle(items), picks: [], at: 0, group };
};

const quizView = () => {
  const total = quiz.items.length, wrap = box('quiz');
  const right = quiz.items.filter((q, i) => quiz.picks[i] === q.answer).length;
  const steps = box('steps');
  steps.setAttribute('aria-hidden', 'true');
  quiz.items.forEach((q, i) => steps.append(el('i', null, `${quiz.picks[i] == null ? '' : quiz.picks[i] === q.answer ? 'yes' : 'no'}${i === quiz.at ? ' at' : ''}`)));
  const leave = () => { quiz = null; paint('today', 'practice'); $('practice').scrollIntoView(); };
  const top = box('row', button('Close', 'btn', leave), steps);
  if (quiz.at >= total) {
    const again = button('Try again', 'btn main', () => {
      if (quiz.daily) { quiz.keys.forEach(k => delete memory[k]); keep(); startDaily(); } else startSubject(quiz.group);
      showQuiz();
    });
    const head = el('h2', right === total ? 'All correct!' : right >= total * .7 ? 'Good work' : 'Keep going');
    head.tabIndex = -1;
    const row = box('row', again, button('More practice', 'btn', leave));
    row.style.marginTop = '18px';
    wrap.append(top, el('div', `${right}/${total}`, 'score'), head, el('p', right === total ? 'You got every question right.' : 'Read the reasons for the ones you missed, then try again.'), row);
    const missed = quiz.items.filter((q, i) => quiz.picks[i] !== q.answer);
    if (missed.length) wrap.append(...missed.map(q => box('say', el('strong', q.q), el('p', `Answer: ${q.options[q.answer]}. ${q.why}`))));
    const done = el('section');
    done.append(wrap);
    return [box('in', done)];
  }
  const q = quiz.items[quiz.at], pick = quiz.picks[quiz.at], head = el('h3', q.q);
  head.tabIndex = -1;
  wrap.append(top, el('p', `${quiz.title}: question ${quiz.at + 1} of ${total}`, 'soft'), head);
  q.options.forEach((text, i) => {
    const option = button(null, 'opt', () => {
      quiz.picks[quiz.at] = i;
      if (quiz.daily) memory[quiz.keys[quiz.at]] = i; else memory[q.key] = i === q.answer;
      if (quiz.daily && quiz.keys.every(k => memory[k] != null)) memory[`${quiz.daily}-t2`] = true;
      active();
      paint('practice');
      if (quiz.daily) paint('today');
      $('next').focus({ preventScroll: true });
      $('next').scrollIntoView({ block: 'nearest' });
    });
    option.append(el('b', 'ABCD'[i]), el('span', text));
    if (pick != null) { option.disabled = true; if (i === pick) option.classList.add('mine'); if (i === q.answer) option.classList.add('right'); }
    wrap.append(option);
  });
  if (pick != null) {
    const ok = pick === q.answer, say = box(`say${ok ? ' yes' : ''}`, el('strong', ok ? 'Correct' : `Not correct. The answer is ${'ABCD'[q.answer]}.`), el('p', q.why));
    say.setAttribute('role', 'status');
    const next = button(quiz.at + 1 < total ? 'Next question' : 'See my score', 'btn main', () => { quiz.at++; showQuiz(); });
    next.id = 'next';
    wrap.append(say, next);
  }
  const section = el('section');
  section.append(wrap);
  return [box('in', section)];
};

const practiceView = () => {
  if (quiz) return quizView();
  const d = days[now], section = el('section'), keys = [...d.mcq.map((_, i) => `${d.day}-q${i}`), `${d.day}-csat`], done = keys.filter(k => memory[k] != null).length;
  const daily = box('', el('h2', 'Daily practice'), el('p', `${nice(at(d.day))}: 5 questions and 1 for CSAT`), meter(done / keys.length), el('p', `${done} of ${keys.length} answered`, 'soft'));
  daily.append(button(done === keys.length ? 'See my score' : done ? 'Continue' : 'Start', 'btn main', () => { startDaily(); showQuiz(); }));
  const subjects = box('', el('h2', 'Practise a subject'), el('p', 'Ten questions at a time. The ones you missed come first.'));
  bank.forEach((questions, group) => {
    const tried = questions.filter(q => memory[q.key] != null).length, right = questions.filter(q => memory[q.key]).length;
    const pick = button(null, 'pick', () => { startSubject(group); showQuiz(); });
    pick.append(el('b', group === 6 ? 'Ethics' : plan[group].subject), el('small', tried ? `${right} of ${questions.length} right` : `${questions.length} questions`), meter(right / questions.length));
    subjects.append(pick);
  });
  section.append(box('split', daily, subjects));
  return [box('in', section)];
};

const planView = () => {
  const section = el('section'), total = el('p'), bar = box(''), today = gap(START, midnight());
  const count = () => { const done = Object.keys(memory).filter(k => /^p\d/.test(k)).length; total.textContent = `${done} of 147 topics studied`; bar.replaceChildren(meter(done / 147)); };
  count();
  section.append(el('h2', 'Study plan'), total, bar);
  plan.forEach((entry, weekday) => {
    const group = el('details'), tally = el('span', null, 'soft'), head = el('summary', entry.subject);
    const recount = () => { tally.textContent = `${entry.topics.filter((_, w) => memory[planKey(weekday, w)]).length} of ${entry.topics.length}`; count(); };
    head.append(tally);
    group.open = weekday === today % 7;
    group.append(head, el('p', `Read: ${entry.read}`, 'soft'), ...entry.topics.map((topic, week) => {
      const n = week * 7 + weekday, date = new Date(START);
      date.setDate(date.getDate() + n);
      const row = task(topic, planKey(weekday, week), recount, n === today ? 'Today' : nice(date, 'short'));
      if (n === today) row.classList.add('now');
      return row;
    }));
    recount();
    section.append(group);
  });
  return [box('in', section)];
};

const VIEWS = { hero: () => [hero()], today: todayView, news: newsView, practice: practiceView, plan: planView };
const paint = (...names) => { for (const name of names) $(name).replaceChildren(...VIEWS[name]()); };
const draw = () => { if (days.length) paint('hero', 'today', 'news', 'practice', 'plan'); };
const showQuiz = () => {
  paint('practice');
  $('practice').firstChild.classList.add('in-view');
  $('practice').scrollIntoView();
  $('practice').querySelector('[tabindex="-1"]')?.focus({ preventScroll: true });
};

const get = async (url, kind = 'json') => { const reply = await fetch(url, { cache: 'no-cache' }); if (!reply.ok) throw new Error(url); return reply[kind](); };
const watch = new IntersectionObserver(entries => {
  for (const entry of entries) if (entry.isIntersecting) for (const link of document.querySelectorAll('.tabs a')) if (link.hash === `#${entry.target.id}`) link.setAttribute('aria-current', 'true'); else link.removeAttribute('aria-current');
}, { rootMargin: '-35% 0px -60% 0px' });
const load = async () => {
  const [a, b, c] = await Promise.all([get('days.json'), get('plan.json'), get('bank.txt', 'text')]);
  days = a;
  plan = b;
  bank = [];
  for (const line of c.split(/\r?\n/)) {
    if (line.startsWith('#')) bank.push([]);
    else if (line.trim()) { const [q, ...rest] = line.split('|'), group = bank.length - 1; bank[group].push({ q, options: rest.slice(0, 4), why: rest[4], key: `b${group}-${bank[group].length}` }); }
  }
  draw();
  for (const id of ['today', 'news', 'practice', 'plan']) watch.observe($(id));
  if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
};
let seen = iso(midnight());
document.addEventListener('visibilitychange', async () => {
  if (document.hidden || quiz) return;
  try {
    const fresh = await get('days.json'), newDay = fresh[0].day !== days[0]?.day;
    if (newDay || seen !== iso(midnight())) { days = fresh; now = 0; seen = iso(midnight()); draw(); if (newDay) toast('Today’s lesson is ready'); }
  } catch {}
});

const root = document.documentElement;
if (memory.theme) root.dataset.theme = memory.theme;
$('theme').addEventListener('click', () => {
  const dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  memory.theme = root.dataset.theme = dark ? 'light' : 'dark';
  keep();
});
$('share').addEventListener('click', async () => {
  const url = location.origin + location.pathname;
  try {
    if (navigator.share) await navigator.share({ title: 'Daily UPSC study', text: 'Free daily UPSC study: a topic, news and practice questions.', url });
    else { await navigator.clipboard.writeText(url); toast('Link copied'); }
  } catch (error) { if (error.name !== 'AbortError') toast('Copy the link from the address bar'); }
});
load().catch(() => { $('today').replaceChildren(box('in', el('p', 'The lesson did not load. Check your connection and try again.'), button('Try again', 'btn main', () => location.reload()))); });
}
