// The conversation: what was said becomes a saved change, an answer or a question.
import { cancelTalk, getSpeech, sendRecording, sendSentence, undoBatch, whenFree } from './api.js';
import { newId } from './dom.js';
import { learnFrom } from './lessons.js';
import { createListening } from './listening.js';
import { afterForm, isTooOld, maySendItself, newTurn } from './lost.js';
import { micState, setMic } from './mic.js';
import { clearSentence, openHelp, openSheet } from './sheets.js';
import { allowSound, hush, offer, quiet, say, spokenReply } from './sound.js';
import { currentSlip, setSlip } from './slip.js';
import { createActs } from './acts.js';
import { answerSlip, changeSlip, formAction, noteSlip, questionSlip, retryAction, typeAction } from './slips.js';
import { createSummary, WAITING } from './summary.js';
import { markTouched } from './week.js';

const DONE_FOR = 2500;
const QUESTION_LASTS = 5 * 60 * 1000 + 2000;
const LOST = ['offline', 'unavailable', 'busy'];
const FIXED = ['off_topic', 'not_found']; // one fixed sentence, and nothing saved
const BY_HAND = ['offline', 'unavailable', 'limit'];

/** refresh() reloads the list; openEntry(entry) and openAdd() open the form; onNoVisitor() starts over; whereItWent(changes) says what is out of sight. */
export function createTalk({ refresh, askPrice, openAdd, openEntry, onNoVisitor, whereItWent }) {
  let question = null;
  let expiry = 0;
  let settle = 0;
  let lost = null; // a turn whose reply never came, with its code and slip
  let undoable = null; // the slip of the last change, kept with its Undo until something new is sent
  let sending = 0; // counts what was sent, so that a cancelled one is recognised when it answers

  const listening = createListening({ onClip: send, onRest: rest, onFailed: failed, onRefused: openHelp });
  const hands = listening.hands;
  const summary = createSummary({ onSummary: showSummary, onFailed: summaryFailed });
  const idle = () => !['listening', 'working'].includes(micState());
  const acts = createActs({
    onFailed: (code, again) => {
      if (code === 'no_visitor') startOver();
      else explain(code, LOST.includes(code) ? [retryAction(again)] : []);
    },
    onOver: () => { if (idle()) rest(); refresh(); },
  });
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
    setSlip(questionSlip(question, note, more, cancel, undoable));
  }

  const showNote = (note, more = []) => setSlip(noteSlip(note, more, dismiss));

  /** What a recording, a sentence or the form changed. */
  function showChanges(result, byHand = false) {
    if (!result.changes.length && !result.answer) return;
    keepChanges(result, byHand);
    setSlip(undoable);
  }
  function keepChanges(result, byHand) {
    markTouched(result.changes.filter((change) => change.after).map((change) => change.after.id));
    undoable = changeSlip(result, { byHand, went: whereItWent(result.changes), onEdit: openEntry, onUndo: () => undo(result.batch_id), onClose: dismiss });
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
    const fixed = FIXED.includes(result.kind);
    // After a fixed sentence an open question still waits, and still ends when it would have.
    if (!fixed || result.question !== question) setQuestion(result.question);
    if (!fixed) learnFrom(result);
    if (result.purchase && askPrice({ ...result.purchase, nudge: result.nudge ?? result.purchase.nudge })) { setSlip(null); return done(); }
    if (question) {
      // An expense in the same sentence is saved, whatever becomes of the question.
      if (result.changes.length) keepChanges(result, false);
      showQuestion(fixed ? result.kind : null);
      rest();
    } else if (result.kind === 'gave_up') {
      showNote('gave_up', [typeAction(openTyped), formAction(openAdd)]);
      rest();
    } else {
      if (result.kind === 'saved') showChanges(result);
      else setSlip(answerSlip({ said: result.transcript, text: result.answer }, dismiss));
      (fixed ? rest : done)();
    }
    spokenReply(result.question || result.answer ? getSpeech : null, hands);
  }

  const openTyped = () => openSheet('typed-sheet');
  function resetHistory() {
    hands.cancel();
    lost = null;
    forgetChange();
    hush();
    setQuestion(null);
    setSlip(null);
    if (idle()) rest();
  }
  function startOver() {
    resetHistory();
    rest();
    onNoVisitor();
  }
  function explain(code, more) {
    const buttons = [...more, ...(BY_HAND.includes(code) ? [formAction(openAdd)] : []),
      ...(['bad_audio', 'not_understood'].includes(code) ? [typeAction(openTyped)] : [])];
    if (question) showQuestion(code && `err_${code}`, buttons);
    else if (code) showNote(`err_${code}`, buttons);
  }

  /** A recording or sentence that did not work. */
  function failed(code, turn = null) {
    hands.cancel();
    if (code === 'no_visitor') {
      startOver();
      return;
    }
    const again = turn && LOST.includes(code);
    explain(code, again ? [retryAction(resend)] : []);
    if (again) lost = { ...turn, code, slip: currentSlip() };
    if (again || code === 'limit') rest();
    else setMic('failed');
  }

  async function run(turn) {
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
      const result = await whenFree(turn.send, isWanted);
      if (isWanted()) { show(result); return refresh(result); }
      // Cancelled too late: it was saved, so the user must see it.
      else if (result.changes.length) showChanges(result);
    } catch (error) {
      if (isWanted()) failed(error.code ?? 'unavailable', turn);
    }
    refresh();
  }
  function resend() {
    if (lost && isTooOld(lost)) giveUpLost();
    else if (lost) run(lost);
  }

  /** Once by itself when the connection is back. The user can still try as often as they like. */
  function backOnline() {
    if (!lost || !idle()) return;
    if (maySendItself(lost)) run({ ...lost, tried: true });
    else if (isTooOld(lost)) giveUpLost();
  }
  function giveUpLost() {
    if (lost.answering) setQuestion(null);
    lost = null;
    hush();
    showNote('err_expired', [formAction(openAdd)]);
    rest();
    refresh();
  }
  function send(audio) {
    const id = newId();
    rest();
    run(newTurn(() => sendRecording(audio, id), Boolean(question)));
  }
  function sendTyped(text, clear = clearSentence) {
    hands.cancel();
    allowSound();
    const id = newId();
    run(newTurn(async () => {
      const result = await sendSentence(text, id);
      clear();
      return result;
    }, Boolean(question)));
  }

  function tapMic() {
    quiet();
    allowSound();
    summary.drop();
    if (hands.active()) hands.cancel();
    else if (micState() === 'listening') listening.finish();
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

  const undo = (batch) => acts.act(async () => {
    await undoBatch(batch);
    hush();
    forgetChange();
    showNote('undone');
  }, () => undo(batch));

  const cancel = () => acts.act(async () => {
    await cancelTalk();
    hush();
    lost = null;
    setQuestion(null);
    setSlip(undoable);
  }, () => cancel());

  function showSummary(week, over) {
    hush();
    if (week) setSlip(answerSlip(week, dismiss));
    else showNote('week_empty');
    if (week) say(week.getSound, WAITING, over);
  }

  function summaryFailed(code) {
    if (code === 'no_visitor') startOver();
    else showNote(code === 'unavailable' ? 'err_story' : `err_${code}`, LOST.includes(code) ? [retryAction(summary.hear)] : []);
  }

  /** The server knows whether a question is still open, for example after a reload or five minutes. */
  function syncQuestion(open) {
    if (!idle() || acts.isBusy() || lost || open === question) return;
    setQuestion(open);
    // What was just explained stays above the question.
    if (open) showQuestion(currentSlip()?.note);
    else if (currentSlip()?.isQuestion) {
      hush();
      setSlip(undoable);
    }
    rest();
  }

  function leave() {
    hands.cancel();
    quiet();
    if (micState() !== 'listening') return;
    listening.discard();
    failed(null);
  }

  function savedByHand(result) {
    lost = afterForm(lost, result, currentSlip());
    hush();
    showChanges(result, true);
    if (idle()) done();
  }

  /** An answer stays in the language it was written in, so it goes when the language changes. */
  function forgetAnswer() {
    hands.cancel();
    summary.drop();
    const slip = currentSlip();
    if (!slip?.text || slip.isQuestion) return;
    hush();
    if (slip.changes) undoable = { ...slip, text: null };
    setSlip(slip.changes ? undoable : null);
  }

  return { hands, resetHistory, tapMic, drop, sendTyped, hearWeek: summary.hear, syncQuestion, backOnline, leave, savedByHand, showNote, forgetAnswer };
}
