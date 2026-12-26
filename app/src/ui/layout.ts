/** Which of the three layouts is in use. The same limits stand in styles/main.css. */
const q = (s: string): boolean => matchMedia(s).matches
/** held sideways, or a very low window */
export const isLow = (): boolean => q('(max-height: 500px)')
export const isPhone = (): boolean => q('(max-width: 760px) and (min-height: 501px)')
export const isSmall = (): boolean => isLow() || isPhone()
export const isTouch = (): boolean => q('(pointer: coarse)')
/** 'Click' or 'Tap', for sentences */
export const press = (start = true): string => { const w = isTouch() ? 'Tap' : 'Click'; return start ? w : w.toLowerCase() }
