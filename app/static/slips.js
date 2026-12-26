// What slips are made of: the buttons they can offer, and the kinds there are.
import { currentSlip } from './slip.js';
import { soundAction } from './sound.js';

export const closeAction = (onClick) => ({ key: 'close', label: 'close', picture: 'close', onClick });
export const cancelAction = (onClick) => ({ key: 'cancel', label: 'cancel', onClick });
export const retryAction = (onClick) => ({ key: 'retry', label: 'retry', picture: 'retry', onClick });
export const undoAction = (onClick) => ({ key: 'undo', label: 'undo', picture: 'undo', onClick });
export const typeAction = (onClick) => ({ key: 'type', label: 'typed_open', picture: 'keyboard', onClick });
export const monthAction = (onClick) => ({ key: 'month', label: 'see_that_month', picture: 'month', onClick });
export const formAction = (onClick) => ({ key: 'add', label: 'add_by_hand', picture: 'form', onClick });
export const copyAction = (onClick, copied) => ({ key: 'copy', label: copied ? 'copied' : 'copy_link', onClick });

export const noteSlip = (note, more, onClose) => ({ note, actions: () => [...more, closeAction(onClose)] });

export const answerSlip = ({ said, text }, onClose) => ({
  said, text, actions: () => [...soundAction(), closeAction(onClose)],
});

export const questionSlip = (text, note, more, onCancel) => ({
  note, text, loud: true, isQuestion: true, actions: () => [...more, ...soundAction(), cancelAction(onCancel)],
});

/** Loud when words alone altered an expense, because they may have been misheard. went: a day the list does not show. */
export const changeSlip = ({ transcript = null, answer = null, goal_note: left = null, changes }, { byHand, went, onEdit, onUndo, onClose }) => ({
  said: transcript, changes, note: went?.note, left, text: answer, onEdit,
  loud: !byHand && changes.some((change) => change.before),
  actions: () => [undoAction(onUndo), ...(went ? [monthAction(() => { onClose(); went.open(); })] : []), ...(currentSlip()?.text ? soundAction() : []), closeAction(onClose)],
});
