import { cx } from './cx.js';

/** role: user | assistant; typing показує індикатор «ШІ думає»; lang — мова тексту, якщо вона інша, ніж у сторінки. */
export function ChatMessage({ role = 'assistant', typing, lang, children }) {
  return (
    <div className={cx('cs-msg', `cs-msg--${role}`)} lang={lang}>
      <div className="cs-msg__bubble">
        {typing ? (
          <span className="cs-typing" role="status" aria-label="Assistant is typing">
            <i />
            <i />
            <i />
          </span>
        ) : (
          children
        )}
      </div>
    </div>
  );
}
