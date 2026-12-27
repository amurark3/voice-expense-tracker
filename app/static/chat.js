// One view of the same book and the same mic. Fetch older pages upward, keeping the line being read still.
import { send, undoBatch } from './api.js';
import { stopReading } from './chatvoice.js';
import { drawTurns } from './chatpage.js';
import { byId } from './dom.js';
import { t } from './i18n.js';
import { micState } from './mic.js';
import { addView, onView, takeStep, turnTo, view } from './views.js';

const active = () => view() === 'chat';
const busy = () => ['listening', 'working'].includes(micState());
let talk, refresh, today, showPicker, paper, body, input, earlier, clear, error;
let turns = [], next = null, reading = false, writing = false, generation = 0, loaded = false;
let atEnd = true; // whether they were reading the newest turn, whatever has grown or shrunk around it since

function fillBox(text) {
  input.value = text;
  input.focus();
}

/** A suggestion says all that is needed, so one tap sends it. What they were writing stays. */
function ask(text) {
  if (busy() || writing) return;
  talk.sendTyped(text, () => { if (active()) showNewest(); });
}

function fail(reason) {
  if (reason.code === 'no_visitor') return showPicker();
  error.textContent = t(`err_${reason.code ?? 'unavailable'}`);
  byId('chat-retry').hidden = false;
}

const newestTop = () => (body.lastElementChild?.lastElementChild?.getBoundingClientRect().top ?? 0)
  - paper.getBoundingClientRect().top;

/** The newest turn in full, or from its first line when it is taller than the page. */
function showNewest() {
  paper.scrollTop = paper.scrollHeight;
  const top = newestTop();
  if (top < 0) paper.scrollTop += top;
  atEnd = true;
}

function scrolled() {
  atEnd = newestTop() <= 1 || paper.scrollHeight - paper.scrollTop - paper.clientHeight < 32;
  if (paper.scrollTop < 60) read(true);
}

function draw(page, older) {
  const bottom = atEnd;
  const last = turns[0]?.id;
  const usedButton = older && document.activeElement === earlier;
  const wasLoaded = loaded;
  loaded = true;
  const focused = body.contains(document.activeElement) ? document.activeElement.closest('article')?.id : null;
  const focusKey = document.activeElement?.dataset?.key;
  const anchor = [...body.querySelectorAll('article')].find(n =>
    n.getBoundingClientRect().bottom > paper.getBoundingClientRect().top);
  const top = anchor?.getBoundingClientRect().top;
  turns = page.turns;
  next = page.next;
  earlier.hidden = !next;
  clear.hidden = !turns.length && !page.question;
  drawTurns(body, turns, today(), { undo, undoTry, ask, fillBox });
  if (focused) (byId(focused)?.querySelector(focusKey ? '[data-key="' + focusKey + '"]' : 'button') ?? byId(focused) ?? input).focus({ preventScroll: true });

  if (usedButton && page.added) byId('chat-turn-' + page.added)?.focus();
  else if (anchor && byId(anchor.id) && (older || !bottom)) {
    paper.scrollTop += byId(anchor.id).getBoundingClientRect().top - top;
  } else if (turns.length) showNewest();
  else paper.scrollTop = 0;
  if (!older && wasLoaded && last !== turns[0]?.id) {
    byId('chat-news').textContent = turns.length ? byId('chat-turn-' + turns[0].id).textContent : '';
  }
}

async function read(older = false) {
  if (!active() || (older && (!next || reading))) return;
  const mine = ++generation;
  const wanted = () => active() && mine === generation;
  reading = true;
  paper.setAttribute('aria-busy', 'true');
  input.placeholder = t('typed_label');
  error.textContent = '';
  byId('chat-retry').hidden = true;
  try {
    const page = await send(older ? '/chat?before=' + next : '/chat');
    if (!wanted()) return;
    if (older) {
      page.added = page.turns.at(-1)?.id;
      page.turns = [...turns, ...page.turns];
    } else {
      // A change elsewhere can affect Undo on an older page too.
      const oldest = turns.at(-1)?.id;
      while (page.next && page.next > oldest && wanted()) {
        const more = await send('/chat?before=' + page.next);
        page.turns.push(...more.turns);
        page.next = more.next;
      }
    }
    if (!wanted()) return;
    if (!older) talk.syncQuestion(page.question);
    draw(page, older);
  } catch (reason) {
    if (wanted()) fail(reason);
  } finally {
    if (wanted()) {
      reading = false;
      paper.setAttribute('aria-busy', 'false');
    }
  }
}

async function change(job) {
  if (writing || busy()) return;
  writing = true;
  try {
    await job();
    await refresh();
  } catch (reason) {
    await read();
    fail(reason);
  } finally {
    writing = false;
  }
}

const undoTry = id => undo(id, () => send('/chat/' + id + '/undo-try', { method: 'POST' }));

function undo(id, job = () => undoBatch(id)) {
  return change(async () => {
    await job();
    if (active()) byId('chat-news').textContent = t('undone');
    talk.resetHistory();
  });
}

function chooseHands(on) {
  byId('chat-hands').checked = on;
  byId('chat-hands-hint').hidden = !on;
  talk.hands?.choose(on);
}

function cleared() {
  chooseHands(false);
  stopReading();
  generation++;
  reading = false;
  paper.setAttribute('aria-busy', 'false');
  talk.resetHistory();
  if (active()) draw({ turns: [], next: null }, false);
}

function erase() {
  if (writing || busy() || !window.confirm(t('chat_confirm'))) return;
  return change(async () => {
    await send('/chat', { method: 'DELETE' });
    cleared();
    input.value = '';
    if (active()) byId('chat-title').focus();
  });
}

function show() {
  turnTo('chat');
  window.scrollTo(0, 0);
  byId('chat-title').focus({ preventScroll: true });
  read();
}

function open() {
  takeStep({ view: 'chat' });
  show();
}

function leave(name) {
  byId('chat').hidden = name !== 'chat';
  if (name === 'chat') return;
  chooseHands(false);
  stopReading();
  generation++;
  turns = [];
  next = null;
  loaded = false;
  body.replaceChildren();
  byId('chat-news').textContent = '';
}

function submit(event) {
  event.preventDefault();
  const text = input.value.trim();
  if (!text || busy() || writing) return;
  talk.sendTyped(text, () => {
    if (input.value.trim() === text) input.value = '';
    if (active()) showNewest();
  });
}

export function createChat(options) {
  ({ talk, refresh, today, showPicker } = options);
  paper = byId('chat-paper');
  body = byId('chat-turns');
  input = byId('chat-text');
  earlier = byId('chat-older');
  clear = byId('chat-clear');
  error = byId('chat-error');
  chooseHands(false);
  byId('chat-hands').addEventListener('change', event => chooseHands(event.target.checked));
  addView('chat', { isState: state => state?.view === 'chat', show });
  onView(leave);
  window.addEventListener('conversationcleared', cleared);
  byId('chat-form').addEventListener('submit', submit);
  earlier.addEventListener('click', () => read(true));
  paper.addEventListener('scroll', scrolled);
  // The slip and the hands-free hint take room from the turns. Whoever reads the newest one keeps seeing it.
  if (window.ResizeObserver) new ResizeObserver(() => { if (atEnd && turns.length) showNewest(); }).observe(paper);
  clear.addEventListener('click', erase);
  byId('chat-retry').addEventListener('click', () => read());
  return { open, refresh: () => read() };
}
