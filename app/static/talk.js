// The conversation: from a tap on the mic to a saved change, an answer or a question.
import { cancelTalk, getSpeech, getSummary, sendRecording, sendSentence, undoBatch, whenFree } from './api.js';
import { newId } from './dom.js';
import { micState, setMic, showLevel, showSecond } from './mic.js';
import { createRecorder, NoMicrophone } from './recorder.js';
import { clearSentence, openHelp, openSheet } from './sheets.js';
import { allowSound, hush, offer, pauseSound, say, sayReady, soundAction } from './sound.js';
import { currentSlip, setSlip } from './slip.js';
import { markTouched } from './week.js';

const ACCIDENT_SECONDS = 0.7;
const DONE_FOR = 2500;
const QUESTION_LASTS = 5 * 60 * 1000 + 2000;
const RETRY = ['offline', 'unavailable', 'busy'];
const BY_HAND = ['offline', 'unavailable', 'limit'];

/** refresh() reloads the list; openEntry(entry) opens it for changing; openAdd() opens the sheet to add by hand; onNoVisitor() starts over. */
export function createTalk({ refresh, openAdd, openEntry, onNoVisitor }) {
  let question = null;
  let expiry = 0;
  let settle = 0;
  let resend = null; // sends the last recording again after its reply was lost
  let undoable = null; // the last change, kept with its Undo until the next recording
  let acting = false; // undo, cancel or the summary is on its way

  const recorder = createRecorder({
    onLevel: showLevel, onSecond: showSecond, onFull: finish, onLost: () => failed(null),
  });

  const rest = (hint) => setMic(question ? 'answer' : 'ready', hint);
  const idle = () => !['listening', 'working'].includes(micState());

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

  // Buttons for the slip.
  const closeAction = { key: 'close', label: 'close', picture: 'close', onClick: dismiss };
  const typeAction = { key: 'type', label: 'typed_open', picture: 'keyboard', onClick: () => openSheet('typed-sheet') };
  const addAction = { key: 'add', label: 'add_by_hand', picture: 'plus', onClick: openAdd };
  const cancelAction = { key: 'cancel', label: 'cancel', onClick: cancel };
  const retryAction = (onClick) => ({ key: 'retry', label: 'retry', picture: 'retry', onClick });
  const undoAction = (batch) => ({ key: 'undo', label: 'undo', picture: 'undo', onClick: () => undo(batch) });

  function showQuestion(note = null, more = []) {
    offer(getSpeech);
    setSlip({ note, text: question, loud: true, isQuestion: true, actions: () => [...more, ...soundAction(), cancelAction] });
  }

  function showNote(note, more = []) {
    setSlip({ note, actions: () => [...more, closeAction] });
  }

  /** Closing what covers the last change brings that change back. */
  function dismiss() {
    resend = null;
    hush();
    if (currentSlip() === undoable) forgetChange();
    if (question) showQuestion();
    else setSlip(undoable);
    if (idle()) rest();
    refresh();
  }

  function forgetChange() {
    undoable = null;
    markTouched([]);
  }

  /** What a recording, a sentence or the entry sheet changed. Loud when words alone altered an expense. */
  function showChanges({ transcript = null, answer = null, batch_id: batch, changes }, byHand = false) {
    if (!changes.length && !answer) return;
    const edited = !byHand && changes.some((change) => change.before);
    markTouched(changes.filter((change) => change.after).map((change) => change.after.id));
    undoable = {
      said: transcript, changes, text: answer, loud: edited, onEdit: openEntry,
      actions: () => [undoAction(batch), ...(currentSlip()?.text ? soundAction() : []), closeAction],
    };
    setSlip(undoable);
  }

  function show(result) {
    setQuestion(result.kind === 'ask' ? result.question : null);
    if (result.kind === 'ask') {
      showQuestion();
      setMic('answer');
    } else if (result.kind === 'gave_up') {
      showNote('gave_up', [typeAction, addAction]);
      rest();
    } else {
      if (result.kind === 'saved') showChanges(result);
      else setSlip({ said: result.transcript, text: result.answer, actions: () => [...soundAction(), closeAction] });
      done();
    }
    if (result.question || result.answer) say(getSpeech);
  }

  function failed(code, again = null) {
    const more = [
      ...(again && RETRY.includes(code) ? [retryAction(again)] : []),
      ...(BY_HAND.includes(code) ? [addAction] : []),
      ...(['bad_audio', 'not_understood'].includes(code) ? [typeAction] : []),
    ];
    if (code === 'no_visitor') {
      setQuestion(null);
      setSlip(null);
      rest();
      onNoVisitor();
      return;
    }
    // The question stays: a reply that got lost does not end the conversation.
    if (question) showQuestion(code && `err_${code}`, more);
    else if (code) showNote(`err_${code}`, more);
    if (code === 'limit') rest();
    else setMic('failed');
  }

  /** The same job sent again carries the same request_id, so nothing is saved twice. */
  async function run(job) {
    if (!idle()) return;
    hush();
    forgetChange();
    resend = null;
    if (!question) setSlip(null);
    setMic('working');
    let result;
    try {
      result = await whenFree(job);
    } catch (error) {
      const code = error.code ?? 'unavailable';
      if (RETRY.includes(code)) resend = () => run(job);
      failed(code, resend);
      refresh();
      return;
    }
    show(result);
    refresh();
  }

  function sendTyped(text) {
    const id = newId();
    run(async () => {
      const result = await sendSentence(text, id);
      clearSentence();
      return result;
    });
  }

  async function finish() {
    if (micState() !== 'listening') return;
    setMic('working');
    const clip = await recorder.stop();
    if (!clip) return;
    if (clip.seconds < ACCIDENT_SECONDS) {
      rest('mic_too_short');
      return;
    }
    const id = newId();
    rest();
    run(() => sendRecording(clip.audio, id));
  }

  async function begin() {
    resend = null;
    setMic('working');
    try {
      await recorder.start();
      setMic('listening');
    } catch (error) {
      if (error instanceof NoMicrophone) {
        rest();
        openHelp();
      } else {
        setMic('failed');
      }
    }
  }

  function tapMic() {
    pauseSound();
    allowSound();
    if (micState() === 'listening') finish();
    // It may have been saved already, so what was said goes first; saying it again could save it twice.
    else if (micState() === 'failed' && resend) resend();
    else if (idle() && !acting) begin();
  }

  /** One at a time for the smaller actions; failures show on the slip. */
  async function act(job, again) {
    if (acting || !idle()) return;
    acting = true;
    try {
      await job();
    } catch (error) {
      failed(error.code ?? 'unavailable', again);
      rest();
    } finally {
      acting = false;
      refresh();
    }
  }

  const undo = (batch) => act(async () => {
    await undoBatch(batch);
    hush();
    forgetChange();
    showNote('undone');
    rest();
  }, () => undo(batch));

  function cancel() {
    act(async () => {
      await cancelTalk();
      hush();
      resend = null;
      setQuestion(null);
      setSlip(null);
      rest();
    }, cancel);
  }

  function hearWeek() {
    allowSound();
    act(async () => {
      const summary = await whenFree(getSummary);
      if (!summary) {
        showNote('week_empty');
        return;
      }
      hush();
      setSlip({ text: summary.text, actions: () => [...soundAction(), closeAction] });
      if (summary.audio) sayReady(new Blob([Uint8Array.from(atob(summary.audio), (c) => c.charCodeAt(0))], { type: 'audio/mpeg' }));
    }, hearWeek);
  }

  /** The server knows whether a question is still open, for example after a reload or five minutes. */
  function syncQuestion(open) {
    if (!idle() || acting || open === question) return;
    setQuestion(open);
    if (open) showQuestion();
    else if (currentSlip()?.isQuestion) {
      hush();
      setSlip(null);
    }
    rest();
  }

  function leave() {
    pauseSound();
    if (micState() !== 'listening') return;
    recorder.drop();
    setMic('failed');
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

  return { tapMic, sendTyped, hearWeek, syncQuestion, leave, savedByHand, showNote, forgetAnswer };
}
