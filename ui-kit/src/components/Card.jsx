import { cx } from './cx.js';

/** variant: default | elevated | accent; interactive додає hover-стан. */
// titleAs — рівень заголовка картки (h2/h3…), щоб не порушувати порядок заголовків на екрані
export function Card({ variant = 'default', interactive, title, titleAs: Title = 'h3', footer, className, children, ...rest }) {
  return (
    <div
      className={cx('cs-card', variant !== 'default' && `cs-card--${variant}`, interactive && 'cs-card--interactive', className)}
      {...rest}
    >
      {title && <Title className="t-h3 cs-card__title">{title}</Title>}
      {children}
      {footer && <div className="cs-card__footer">{footer}</div>}
    </div>
  );
}
