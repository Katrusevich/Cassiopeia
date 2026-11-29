import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useRef } from 'react';
import * as api from './api.js';
import { addDays, todayISO } from './dates.js';
import { defaultVision, seedTasks } from './mock.js';
import { parseMessage } from './parse.js';

const Ctx = createContext(null);

// Демо-режим зберігає задачі, чат і Vision у браузері, щоб вони не зникали після перезавантаження.
// Сховище може бути недоступне (приватне вікно, заблоковані дані), тому все в try/catch.
const STORE_KEY = 'cassiopeia-demo-v1';
function loadDemo() {
  try {
    return JSON.parse(localStorage.getItem(STORE_KEY)) || null;
  } catch {
    return null;
  }
}
function saveDemo(data) {
  try {
    if (data) localStorage.setItem(STORE_KEY, JSON.stringify(data));
    else localStorage.removeItem(STORE_KEY);
  } catch {
    /* без сховища демо просто працює в пам'яті */
  }
}

const greeting = {
  id: 'g',
  role: 'assistant',
  text: 'Hi! Tell me everything on your mind — tasks, deadlines, plans — and I’ll turn it into a plan for your day.',
};

function reducer(state, a) {
  switch (a.type) {
    case 'add':
      return { ...state, tasks: [...state.tasks, ...a.tasks] };
    case 'toggle':
      return {
        ...state,
        tasks: state.tasks.map((t) => (t.id === a.id ? { ...t, status: t.status === 'done' ? 'todo' : 'done' } : t)),
      };
    case 'forward':
      // Переносимо на наступний слот (завтра) і запам'ятовуємо стару дату для Undo.
      return {
        ...state,
        tasks: state.tasks.map((t) => (t.id === a.id ? { ...t, prevDate: t.date, date: addDays(t.date, 1) } : t)),
      };
    case 'undo':
      return {
        ...state,
        tasks: state.tasks.map((t) => (t.id === a.id && t.prevDate ? { ...t, date: t.prevDate, prevDate: undefined } : t)),
      };
    case 'chat':
      return { ...state, messages: [...state.messages, a.message] };
    case 'proposal':
      return { ...state, proposal: a.proposal };
    case 'live':
      // Знайшли бекенд: переходимо з демо-даних на дані з бази
      // (збережений демо-чат не показуємо: історія приходить із бази)
      return { ...state, live: true, tasks: a.tasks, messages: [greeting] };
    case 'tasks':
      return { ...state, tasks: a.tasks };
    case 'history':
      return { ...state, messages: [greeting, ...a.messages] };
    case 'vision':
      return { ...state, vision: a.text };
    case 'toast':
      return { ...state, toast: a.toast };
    case 'reset':
      // Скинути демо до початкових даних (кнопка Reset demo)
      return { ...initialState(), toast: state.toast };
    default:
      return state;
  }
}

const EXAMPLE = 'Finish the report by 6 PM, call the client at 12:30 tomorrow, and gym in the evening';

function initialState(preset) {
  const base = { tasks: seedTasks(todayISO()), messages: [greeting], proposal: null, vision: defaultVision, toast: null, live: false };
  if (preset === 'plan') {
    // Знімок посеред сценарію: ШІ вже запропонував план, користувач його перевіряє.
    return {
      ...base,
      messages: [
        greeting,
        { id: 'u1', role: 'user', text: EXAMPLE },
        { id: 'a1', role: 'assistant', text: 'I found 3 tasks. Check the plan and adjust anything you like.' },
      ],
      proposal: parseMessage(EXAMPLE, todayISO()),
    };
  }
  const saved = preset ? null : loadDemo();
  return saved ? { ...base, tasks: saved.tasks, messages: saved.messages, vision: saved.vision } : base;
}

/** preset: undefined | 'plan' — початковий стан для демонстрації (Storybook). */
export function AppProvider({ children, preset }) {
  const today = useMemo(() => todayISO(), []);
  const [state, dispatch] = useReducer(reducer, preset, initialState);

  const timer = useRef();
  const hideLater = useCallback(() => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => dispatch({ type: 'toast', toast: null }), 5000);
  }, []);
  const showToast = useCallback(
    (toast) => {
      dispatch({ type: 'toast', toast });
      hideLater();
    },
    [hideLater],
  );
  // Поки тост під курсором або у фокусі, він не зникає (час на Undo для клавіатури й скрінрідера).
  const pauseToast = useCallback(() => clearTimeout(timer.current), []);
  useEffect(() => () => clearTimeout(timer.current), []);

  // Зберігаємо лише в демо-режимі: у живому режимі дані живуть у базі на сервері.
  useEffect(() => {
    if (preset || state.live) return;
    saveDemo({ tasks: state.tasks, messages: state.messages, vision: state.vision });
  }, [preset, state.live, state.tasks, state.messages, state.vision]);

  const resetDemo = useCallback(() => {
    saveDemo(null);
    dispatch({ type: 'reset' });
  }, []);

  const refresh = useCallback(() => api.fetchTasks(today).then((tasks) => dispatch({ type: 'tasks', tasks })), [today]);

  // Є бекенд (той самий сервер) → працюємо з базою й живим ШІ; немає → лишаємось у демо-режимі.
  useEffect(() => {
    if (preset) return undefined; // історії Storybook завжди демо
    let off = false;
    api
      .fetchTasks(today)
      .then((tasks) => {
        if (off) return null;
        dispatch({ type: 'live', tasks });
        // Vision з бази (її читає й агент); порожньо — лишаємо приклад-підказку
        api.fetchVision().then((text) => !off && text && dispatch({ type: 'vision', text })).catch(() => {});
        return api.fetchHistory();
      })
      .then((history) => {
        if (!off && history && history.length) dispatch({ type: 'history', messages: history });
      })
      .catch(() => {});
    return () => {
      off = true;
    };
  }, [today, preset]);

  const fail = () => showToast({ text: 'Could not reach the server. Try again.', tone: 'error' });

  // Після Undo: тост змінюється на «Restored», а фокус повертається на галочку відновленої задачі
  // (інакше фокус лишився б на зниклій кнопці Undo).
  const restored = (t) => {
    showToast({ text: `“${t.title}” restored`, tone: 'success' });
    // невелика пауза: чекаємо, поки React перемалює список і задача знову з'явиться на екрані
    setTimeout(() => document.querySelector(`[data-task-id="${t.id}"] .cs-task__check`)?.focus(), 100);
  };

  // Дії над завданнями: у живому режимі йдуть у бекенд, у демо змінюють локальний стан.
  const actions = {
    toggleTask: (id) => {
      if (!state.live) return dispatch({ type: 'toggle', id });
      const t = state.tasks.find((x) => x.id === id);
      return api.setDone(id, t.status !== 'done').then(refresh).catch(fail);
    },
    forwardTask: (t) => {
      const pushed = (onUndo) => showToast({ text: `“${t.title}” pushed to the next slot`, action: 'Undo', onAction: onUndo });
      if (!state.live) {
        dispatch({ type: 'forward', id: t.id });
        return pushed(() => {
          dispatch({ type: 'undo', id: t.id });
          restored(t);
        });
      }
      // Живий режим: бекенд повертає стан до перенесення, Undo надсилає його назад (/restore)
      return api
        .forwardTask(t.id)
        .then((r) => refresh().then(() => r.previous))
        .then((previous) =>
          pushed(() =>
            api
              .restoreTask(t.id, previous)
              .then(refresh)
              .then(() => restored(t))
              .catch(fail),
          ),
        )
        .catch(fail);
    },
    saveVision: (text) => {
      if (!state.live) return Promise.resolve(dispatch({ type: 'vision', text }));
      return api.saveVision(text).then(() => dispatch({ type: 'vision', text }));
    },
    addQuickTask: (title) => {
      if (!state.live) {
        return dispatch({ type: 'add', tasks: [{ id: Date.now(), title, date: today, time: null, duration: 30, category: 'Personal', priority: 3, status: 'todo' }] });
      }
      return api.quickAdd(title).then(refresh).catch(fail);
    },
    refresh,
  };

  const value = useMemo(
    () => ({ ...state, today, dispatch, showToast, pauseToast, resumeToast: hideLater, resetDemo, ...actions }),
    [state, today, showToast, pauseToast, hideLater, resetDemo, refresh],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useApp = () => useContext(Ctx);
