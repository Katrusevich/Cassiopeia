// Клієнт до FastAPI-бекенду. Працює лише коли ui-kit відкрито з того ж сервера (http://127.0.0.1:8000/app/).
// Усі функції кидають помилку, якщо бекенду немає: store тоді лишається в демо-режимі (parse.js).
const PRIORITY = { high: 1, medium: 2, low: 3 };

async function getJson(url, init) {
  const res = await fetch(url, init);
  if (!res.ok) throw new Error(`${url}: ${res.status}`);
  // Статичні хостинги й Vite dev повертають index.html зі статусом 200: відрізняємо їх за типом відповіді.
  if (!(res.headers.get('content-type') || '').includes('application/json')) throw new Error(`${url}: not JSON`);
  return res.json();
}

const json = (method, body) => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

// Формат завдання бекенду → формат інтерфейсу (див. mock.js)
function toTask(t, date, done) {
  return {
    id: t.id,
    title: t.title,
    date,
    time: t.scheduled_time ? t.scheduled_time.slice(11, 16) : null,
    duration: t.estimated_time,
    category: t.wheel_category || 'No area', // сфера Колеса балансу, яку задав агент
    top: t.is_top_task, // головна задача дня (Top 3) — так само, як її бачить агент
    priority: t.is_top_task ? 1 : PRIORITY[t.priority] ?? 2,
    status: done ? 'done' : 'todo',
    note: t.reschedule_reason || null, // причина переносу, напр. "Moved from 28 Nov: not done"
  };
}

/** Усі завдання: «на сьогодні» з /api/today і ті, що мають дедлайн, з /api/tasks/all. */
export async function fetchTasks(today) {
  const [now, all] = await Promise.all([getJson('/api/today', { cache: 'no-store' }), getJson('/api/tasks/all', { cache: 'no-store' })]);
  const byId = new Map();
  all.tasks.forEach((t) => byId.set(t.id, toTask(t, t.deadline || today, t.completed)));
  [[now.top_tasks, false], [now.minor_tasks, false], [now.completed_tasks, true]].forEach(([list, done]) =>
    list.forEach((t) => byId.set(t.id, toTask(t, today, done))),
  );
  return [...byId.values()];
}

/** Оцінки Колеса балансу (8 сфер, 1–9). Змінюються лише через чат-агента. */
export async function fetchWheel() {
  const d = await getJson('/wheel', { cache: 'no-store' });
  return d.categories.map((c) => ({ label: c.category, value: c.score, plan: c.plan }));
}

/** Поради ШІ за колесом і планом: { text }. */
export const fetchInsights = () => getJson('/wheel/insights', { method: 'POST' });

export async function fetchHistory() {
  const d = await getJson('/chat/history');
  return d.messages.map((m, i) => ({ id: `h${i}`, role: m.role === 'user' ? 'user' : 'assistant', text: m.content }));
}

/** Відповідь ШІ: { ok, reply, quick_replies }. Агент сам створює/переносить завдання в базі. */
export function sendChat(message) {
  const body = new FormData();
  body.append('message', message);
  return getJson('/chat', { method: 'POST', body });
}

export const setDone = (id, done) => getJson(`/api/tasks/${id}/done`, json('PATCH', { done }));
/** Перенести на наступний день; у відповіді `previous` — стан до перенесення (для Undo). */
export const forwardTask = (id) => getJson(`/api/tasks/${id}/forward`, { method: 'POST' });
export const restoreTask = (id, previous) => getJson(`/api/tasks/${id}/restore`, json('POST', previous));
export const fetchVision = () => getJson('/api/vision', { cache: 'no-store' }).then((d) => d.content);
export const saveVision = (content) => getJson('/api/vision', json('PUT', { content }));
export const quickAdd = (title) => getJson('/api/tasks/quick-add', json('POST', { title }));
