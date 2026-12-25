// The buttons a slip can offer, by name.
export const closeAction = (onClick) => ({ key: 'close', label: 'close', picture: 'close', onClick });
export const cancelAction = (onClick) => ({ key: 'cancel', label: 'cancel', onClick });
export const retryAction = (onClick) => ({ key: 'retry', label: 'retry', picture: 'retry', onClick });
export const undoAction = (onClick) => ({ key: 'undo', label: 'undo', picture: 'undo', onClick });
export const typeAction = (onClick) => ({ key: 'type', label: 'typed_open', picture: 'keyboard', onClick });
export const formAction = (onClick) => ({ key: 'add', label: 'add_by_hand', picture: 'form', onClick });
export const copyAction = (onClick, copied) => ({ key: 'copy', label: copied ? 'copied' : 'copy_link', onClick });
