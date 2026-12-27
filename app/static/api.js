// Every request to the server. Failures arrive as one error type with a code to translate.
import { changed } from './bookchanges.js';

const PATIENCE = 60 * 1000;

export class ApiError extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}

export async function send(path, { method = 'GET', json, form } = {}) {
  const waiting = new AbortController();
  const timer = setTimeout(() => waiting.abort(), PATIENCE);
  const headers = json ? { 'Content-Type': 'application/json' } : undefined;
  try {
    const reply = await fetch(`/api${path}`, {
      method, headers, body: json ? JSON.stringify(json) : form, signal: waiting.signal,
    });
    if (reply.ok && reply.headers.get('Content-Type')?.startsWith('audio/')) return await reply.blob();
    const body = await reply.json().catch(() => null);
    if (body?.success) {
      changed(path, body.data);
      return body.data;
    }
    // A proxy in front of the server may answer with a page of its own.
    throw new ApiError(body?.error?.code ?? 'unavailable');
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(waiting.signal.aborted ? 'unavailable' : 'offline');
  } finally {
    clearTimeout(timer);
  }
}

const BUSY_WAIT = 2000;
const BUSY_LIMIT = 45 * 1000;

/** The server handles one thing at a time for each visitor, so a moment later usually works. */
export async function whenFree(job, isWanted = () => true) {
  const until = performance.now() + BUSY_LIMIT;
  for (;;) {
    try {
      return await job();
    } catch (error) {
      if (error.code !== 'busy' || performance.now() + BUSY_WAIT > until || !isWanted()) throw error;
      await new Promise((resolve) => { setTimeout(resolve, BUSY_WAIT); });
      if (!isWanted()) throw error;
    }
  }
}

export const getWeek = () => send('/week');
export const getMonth = (month) => send(`/month?month=${month}`);
export const translateNames = (names) => send('/names', { method: 'POST', json: { names } });
export const setLanguage = (language) => send('/settings', { method: 'PUT', json: { language, clear_talk: true } });
export const sendSentence = (text, id) => send('/sentences', { method: 'POST', json: { text, request_id: id } });
export const addEntry = (fields, id) => send('/entries', { method: 'POST', json: { ...fields, request_id: id } });
export const editEntry = (entry, fields, id) =>
  send(`/entries/${entry}`, { method: 'PATCH', json: { ...fields, request_id: id } });
export const deleteEntry = (entry, id) =>
  send(`/entries/${entry}?request_id=${encodeURIComponent(id)}`, { method: 'DELETE' });
export const undoBatch = (batch) => send(`/batches/${batch}/undo`, { method: 'POST' });
export const cancelTalk = () => send('/talk', { method: 'DELETE' });
export const setGoal = (goal, id) => send('/goal', { method: 'PUT', json: { ...goal, request_id: id } });
export const removeGoal = (id) => send(`/goal?request_id=${encodeURIComponent(id)}`, { method: 'DELETE' });
export const getSpeech = () => send('/speech', { method: 'POST' });
export const getSummary = () => send('/summary', { method: 'POST' });
export const getSummarySound = (id) => send(`/summary/audio?id=${encodeURIComponent(id)}`, { method: 'POST' });

export function sendRecording(audio, id) {
  const form = new FormData();
  form.append('audio', audio, 'recording');
  form.append('request_id', id);
  return send('/recordings', { method: 'POST', form });
}
