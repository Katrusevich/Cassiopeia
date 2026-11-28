import { WHEEL_MAX, wheelData } from '../data/mock.js';
import { BalanceWheel } from './BalanceWheel.jsx';

export default { title: 'Components/BalanceWheel', component: BalanceWheel };

/** Вісім сфер, шкала 1–9 — як у PRD. Зелений шар — оцінка користувача, червоний пунктир — план. */
export const Default = { args: { data: wheelData, max: WHEEL_MAX } };

/** Лише оцінка користувача, без плану (немає задач зі сферами). */
export const RatingOnly = { args: { data: wheelData.map(({ label, value }) => ({ label, value })), max: WHEEL_MAX } };
