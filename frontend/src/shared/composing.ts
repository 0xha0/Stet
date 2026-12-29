/** Whether a key belongs to an input method, such as one for Chinese, that is still putting a word together. Safari
 * ends the composition before it reports the Enter that ended it; only the code 229 tells that one. */
export const isComposing = ({ isComposing, keyCode }: KeyboardEvent) => isComposing || keyCode === 229;
