import { Send, Trash2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Badge, Button, Card, ChatMessage, Field } from '../components/index.js';
import * as api from '../data/api.js';
import { fmt } from '../data/dates.js';
import { parseMessage } from '../data/parse.js';
import { useApp } from '../data/store.jsx';

const CYRILLIC = /[а-яіїєґ]/i;
const EXAMPLE ='Finish the report by 6 PM, call the client at 12:30 tomorrow, and gym in the evening';

export function Chat({ navigate }) {
  const { messages, proposal, live, today, dispatch, showToast, refresh } = useApp();
  const [text, setText] = useState('');
  const [thinking, setThinking] = useState(false);
  const timer = useRef();

  useEffect(() => () => clearTimeout(timer.current), []);
  // до самого низу сторінки: поле вводу й меню «липкі», тож останнє повідомлення має бути над ними
  useEffect(() => {
    window.scrollTo?.(0, document.documentElement.scrollHeight);
  }, [messages, proposal, thinking]);

  const say = (message) => dispatch({ type: 'chat', message: { id: `${Date.now()}-${Math.random()}`, role: 'assistant', ...message } });

  // Демо-розбір: розпізнано завдання → картка плану, інакше — прохання уточнити.
  const demoReply = (value) => {
    const tasks = parseMessage(value, today);
    if (tasks.length) {
      say({ text: `I found ${tasks.length} task${tasks.length > 1 ? 's' : ''}. Check the plan and adjust anything you like.` });
      dispatch({ type: 'proposal', proposal: tasks });
    } else {
      say({ text: 'I couldn’t find a task in that. What exactly needs to be done, and by when?' });
    }
  };

  // Живий режим: відповідає Gemini-агент бекенду, а завдання він створює сам, тож після відповіді оновлюємо список.
  const liveReply = async (value) => {
    try {
      const r = await api.sendChat(value);
      say({ text: r.reply, quickReplies: r.quick_replies });
      await refresh();
    } catch {
      say({ text: 'The AI is not available right now (check GEMINI_API_KEY on the server). Switching to demo mode for this message.' });
      demoReply(value);
    }
  };

  const submit = (raw) => {
    const value = raw.trim();
    if (!value || thinking) return;
    dispatch({ type: 'chat', message: { id: Date.now(), role: 'user', text: value } });
    dispatch({ type: 'proposal', proposal: null });
    setText('');
    setThinking(true);
    if (live) {
      liveReply(value).finally(() => setThinking(false));
    } else {
      // Імітуємо роботу ШІ невеликою паузою
      timer.current = setTimeout(() => {
        demoReply(value);
        setThinking(false);
      }, 900);
    }
  };

  const send = (e) => {
    e?.preventDefault();
    submit(text);
  };

  const edit = (id, title) => dispatch({ type: 'proposal', proposal: proposal.map((t) => (t.id === id ? { ...t, title } : t)) });
  const remove = (id) => dispatch({ type: 'proposal', proposal: proposal.filter((t) => t.id !== id) });

  const confirm = () => {
    const tasks = proposal.filter((t) => t.title.trim());
    // Живий режим (запасний шлях після збою ШІ): зберігаємо в базу; демо: тільки в пам'яті сторінки
    if (live) Promise.all(tasks.map((t) => api.quickAdd(t.title))).then(refresh);
    else dispatch({ type: 'add', tasks });
    dispatch({ type: 'proposal', proposal: null });
    say({ text: 'Done — your plan is on the Today screen.' });
    showToast({ text: `${tasks.length} task${tasks.length > 1 ? 's' : ''} added to your day`, tone: 'success' });
    navigate('today');
  };

  const last = messages[messages.length - 1];

  return (
    <div className="chat">
      <header className="screen-head">
        <div>
          <p className="t-eyebrow">AI planner</p>
          <h1 className="t-h1">Chat</h1>
        </div>
        <Badge tone={live ? 'success' : 'neutral'}>{live ? 'Live AI' : 'Demo mode'}</Badge>
      </header>

      <div className="chat__log" aria-live="polite">
        {messages.flatMap((m) =>
          // відповідь агента, розділену порожніми рядками, показуємо кількома бульбашками
          (m.role === 'assistant' ? m.text.split(/\n\s*\n/) : [m.text])
            .filter((part) => part.trim())
            .map((part, i) => (
              // інтерфейс англійський (lang="en"), а ШІ відповідає українською: позначаємо такі бульбашки,
              // щоб скрінрідер читав їх українською вимовою
              <ChatMessage key={`${m.id}-${i}`} role={m.role} lang={CYRILLIC.test(part) ? 'uk' : undefined}>
                {part.trim()}
              </ChatMessage>
            )),
        )}
        {thinking && <ChatMessage typing />}

        {!thinking && last?.quickReplies?.length > 0 && (
          <div className="quick-replies">
            {last.quickReplies.map((q) => (
              <Button key={q} variant="outline" size="sm" onClick={() => submit(q)}>
                {q}
              </Button>
            ))}
          </div>
        )}

        {proposal && (
          <Card variant="accent" titleAs="h2" title="Your plan">
            <div className="stack">
              {proposal.length === 0 && <p className="t-small t-muted">No tasks left in the plan.</p>}
              {proposal.map((t) => (
                <div key={t.id} className="proposal-row">
                  <Field label="Task title" value={t.title} onChange={(e) => edit(t.id, e.target.value)} error={t.title.trim() ? undefined : 'Title can’t be empty'} />
                  <div className="proposal-row__meta">
                    <Badge tone="gold">{t.time || 'any time'}</Badge>
                    <Badge>{fmt(t.date, { weekday: 'short', day: 'numeric', month: 'short' })}</Badge>
                    <Badge tone={t.priority === 1 ? 'error' : 'neutral'}>P{t.priority}</Badge>
                    <Button variant="ghost" size="sm" icon={Trash2} aria-label={`Remove ${t.title}`} onClick={() => remove(t.id)} />
                  </div>
                </div>
              ))}
            </div>
            <div className="cs-card__footer">
              <Button onClick={confirm} disabled={!proposal.some((t) => t.title.trim())}>
                Add to my day
              </Button>
              <Button variant="ghost" onClick={() => dispatch({ type: 'proposal', proposal: null })}>
                Discard
              </Button>
            </div>
          </Card>
        )}
      </div>

      <form className="chat__composer" onSubmit={send}>
        <Field
          multiline
          label="Message"
          placeholder="Tell me what’s on your mind…"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) send(e);
          }}
          rows={2}
        />
        <div className="row-between">
          <Button variant="ghost" size="sm" onClick={() => setText(EXAMPLE)}>
            Use an example
          </Button>
          <Button type="submit" icon={Send} disabled={!text.trim() || thinking}>
            Send
          </Button>
        </div>
      </form>
    </div>
  );
}
