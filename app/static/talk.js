// The conversation: what was said becomes a saved change, an answer or a question.
import { cancelTalk, getSpeech, sendRecording, sendSentence, undoBatch, whenFree } from './api.js';
import { newId } from './dom.js';
import { learnFrom } from './lessons.js';
import { createListening } from './listening.js';
import { micState, setMic } from './mic.js';
import { clearSentence, openHelp, openSheet } from './sheets.js';
import { allowSound, hush, offer, quiet, say, sayReady, soundAction } from './sound.js';
import { currentSlip, setSlip } from './slip.js';
import { cancelAction, closeAction, formAction, retryAction, typeAction, undoAction } from './slips.js';
import { createSummary } from './summary.js';
import { markTouched } from './week.js';

const DONE_FOR = 2500;
const QUESTION_LASTS = 5 * 60 * 1000 + 2000;
const LOST = ['offline', 'unavailable', 'busy'];
const BY_HAND = ['offline', 'unavailable', 'limit'];

/** refresh() reloads the list; openEntry(entry) and openAdd() open the form; onNoVisitor() starts over. */
export function createTalk({ refresh, openAdd, openEntry, onNoVisitor }) {
  let question = null;
  let expiry = 0;
  let settle = 0;
  let lost = null; // { code, job, slip, tried }: something sent whose reply never came
  let undoable = null; // the slip of the last change, kept with its Undo until something new is sent
  let sending = 0; // counts what was sent, so that a cancelled one is recognised when it answers
  let acting = false; // an undo or a cancel is on its way

  const listening = createListening({
    onClip: send, onRest: rest, onFailed: failed, onRefused: openHelp,
  });
  const summary = createSummary({ onSummary: showSummary, onFailed: summaryFailed });
  const idle = () => !['listening', 'working'].includes(micState());

  /** The state between two turns. A lost reply comes first: speaking again could save it twice. */
  function rest(hint) {
    if (lost) setMic('failed', 'retry');
    else setMic(question ? 'answer' : 'ready', hint);
  }

  function done() {
    setMic(question ? 'answer' : 'done');
    clearTimeout(settle);
    settle = setTimeout(() => { if (micState() === 'done') rest(); }, DONE_FOR);
  }

  function setQuestion(text) {
    question = text;
    clearTimeout(expiry);
    if (text) expiry = setTimeout(refresh, QUESTION_LASTS);
  }

  function showQuestion(note = null, more = []) {
    offer(getSpeech);
    setSlip({
      note, text: question, loud: true, isQuestion: true,
      actions: () => [...more, ...soundAction(), cancelAction(cancel)],
    });
  }

  function showNote(note, more = []) {
    setSlip({ note, actions: () => [...more, closeAction(dismiss)] });
  }

  /** What a recording, a sentence or the form changed. Loud when words alone altered an expense. */
  function showChanges({ transcript = null, answer = null, batch_id: batch, changes }, byHand = false) {
    if (!changes.length && !answer) return;
    markTouched(changes.filter((change) => change.after).map((change) => change.after.id));
    undoable = {
      said: transcript, changes, text: answer, onEdit: openEntry,
      loud: !byHand && changes.some((change) => change.before),
      actions: () => [undoAction(() => undo(batch)), ...(currentSlip()?.text ? soundAction() : []), closeAction(dismiss)],
    };
    setSlip(undoable);
  }

  function forgetChange() {
    undoable = null;
    markTouched([]);
  }

  /** Closing a slip brings back what it covered, the most important first. */
  function dismiss() {
    const closed = currentSlip();
    hush();
    if (closed === lost?.slip) lost = null;
    if (closed === undoable) forgetChange();
    if (lost) {
      if (question) offer(getSpeech);
      setSlip(lost.slip);
    } else if (question) showQuestion();
    else setSlip(undoable);
    if (idle()) rest();
    refresh();
  }

  function show(result) {
    setQuestion(result.kind === 'ask' ? result.question : null);
    learnFrom(result);
    if (result.kind === 'ask') {
      showQuestion();
      setMic('answer');
    } else if (result.kind === 'gave_up') {
      showNote('gave_up', [typeAction(openTyped), formAction(openAdd)]);
      rest();
    } else {
      if (result.kind === 'saved') showChanges(result);
      else setSlip({ said: result.transcript, text: result.answer, actions: () => [...soundAction(), closeAction(dismiss)] });
      done();
    }
    if (result.question || result.answer) say(getSpeech);
  }

  const openTyped = () => openSheet('typed-sheet');

  function startOver() {
    lost = null;
    setQuestion(null);
    setSlip(null);
    rest();
    onNoVisitor();
  }

  /** The question stays on the slip: a reply that got lost does not end the conversation. */
  function explain(code, more) {
    const buttons = [...more, ...(BY_HAND.includes(code) ? [formAction(openAdd)] : []),
      ...(['bad_audio', 'not_understood'].includes(code) ? [typeAction(openTyped)] : [])];
    if (question) showQuestion(code && `err_${code}`, buttons);
    else if (code) showNote(`err_${code}`, buttons);
  }

  /** A recording or sentence that did not work. */
  function failed(code, job = null, tried = false) {
    if (code === 'no_visitor') {
      startOver();
      return;
    }
    const again = job && LOST.includes(code);
    explain(code, again ? [retryAction(resend)] : []);
    if (again) lost = { code, job, tried, slip: currentSlip() };
    if (again || code === 'limit') rest();
    else setMic('failed');
  }

  /** The same job sent again carries the same request_id, so nothing is saved twice. */
  async function run(job, tried = false) {
    if (!idle()) return;
    sending += 1;
    const mine = sending;
    const isWanted = () => mine === sending;
    summary.drop();
    hush();
    lost = null;
    forgetChange();
    if (!question) setSlip(null);
    setMic('working');
    try {
      const result = await whenFree(job, isWanted);
      if (isWanted()) show(result);
      // Cancelled too late: it was saved, so the user must see it.
      else if (result.changes.length) showChanges(result);
    } catch (error) {
      if (isWanted()) failed(error.code ?? 'unavailable', job, tried);
    }
    refresh();
  }

  function resend() {
    if (lost) run(lost.job, lost.tried);
  }

  /** Once by itself when the connection is back. The user can still try as often as they like. */
  function backOnline() {
    if (lost?.code === 'offline' && !lost.tried && idle()) run(lost.job, true);
  }

  function send(audio) {
    const id = newId();
    rest();
    run(() => sendRecording(audio, id));
  }

  function sendTyped(text) {
    const id = newId();
    run(async () => {
      const result = await sendSentence(text, id);
      clearSentence();
      return result;
    });
  }

  function tapMic() {
    quiet();
    allowSound();
    summary.drop();
    if (micState() === 'listening') listening.finish();
    else if (lost && idle()) resend();
    else if (idle()) listening.begin();
  }

  /** Cancel beside the mic: throws away a recording, or stops waiting for one that was sent. */
  function drop() {
    const isSending = micState() === 'working' && !listening.isOpen();
    listening.discard();
    if (isSending) {
      sending += 1;
      setQuestion(null);
      setSlip(null);
      cancelTalk().catch(() => {}).finally(refresh);
    }
    rest();
  }

  /** One at a time for undo and cancel. They never touch a recording that has begun meanwhile. */
  async function act(job, again) {
    if (acting) return;
    acting = true;
    try {
      await job();
    } catch (error) {
      if (error.code === 'no_visitor') startOver();
      else explain(error.code ?? 'unavailable', LOST.includes(error.code) ? [retryAction(again)] : []);
    } finally {
      acting = false;
      if (idle()) rest();
      refresh();
    }
  }

  const undo = (batch) => act(async () => {
    await undoBatch(batch);
    hush();
    forgetChange();
    showNote('undone');
  }, () => undo(batch));

  const cancel = () => act(async () => {
    await cancelTalk();
    hush();
    lost = null;
    setQuestion(null);
    setSlip(null);
  }, () => cancel());

  function showSummary(week) {
    hush();
    if (week) setSlip({ text: week.text, actions: () => [...soundAction(), closeAction(dismiss)] });
    else showNote('week_empty');
    if (week?.sound) sayReady(week.sound);
  }

  function summaryFailed(code) {
    if (code === 'no_visitor') startOver();
    else showNote(`err_${code}`, LOST.includes(code) ? [retryAction(summary.hear)] : []);
  }

  /** The server knows whether a question is still open, for example after a reload or five minutes. */
  function syncQuestion(open) {
    if (!idle() || acting || lost || open === question) return;
    setQuestion(open);
    if (open) showQuestion();
    else if (currentSlip()?.isQuestion) {
      hush();
      setSlip(undoable);
    }
    rest();
  }

  function leave() {
    quiet();
    if (micState() !== 'listening') return;
    listening.discard();
    failed(null);
  }

  function savedByHand(result) {
    hush();
    showChanges(result, true);
    if (idle()) done();
  }

  /** An answer stays in the language it was written in, so it goes when the language changes. */
  function forgetAnswer() {
    const slip = currentSlip();
    if (!slip?.text || slip.isQuestion) return;
    hush();
    if (slip.changes) undoable = { ...slip, text: null };
    setSlip(slip.changes ? undoable : null);
  }

  return { tapMic, drop, sendTyped, hearWeek: summary.hear, syncQuestion, backOnline, leave, savedByHand, showNote, forgetAnswer };
}
