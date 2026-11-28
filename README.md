# Cassiopeia

**A calm AI planner for your day. You talk, it plans.**

Tell Cassiopeia in your own words what you need to do. It turns your message into tasks,
puts them on the right day, moves what you didn't finish, and helps you keep a healthy balance in life.

## Try it

| | What you get |
|---|---|
| **Live app:** https://cassiopeia-rlc7.onrender.com/ | Real AI chat. Your tasks and wheel are saved on the server. |
| **Demo:** https://katrusevich.github.io/Cassiopeia/ | The same interface with no server. The AI is simulated and data stays in your browser. |

The live app runs on a free plan. If nobody has used it for a while, the first load can take about a minute.

## What you can do

- **Plan by chatting.** Write "Finish the report by 6 PM and go to the gym tonight". The assistant lists the tasks and adds them after you confirm.
- **Change plans easily.** Ask to move, rename or delete a task. The assistant asks you to confirm first.
- **Focus on what matters.** Up to 3 main tasks a day, so your day stays realistic.
- **Never lose a task.** Unfinished tasks move to today automatically, with a short note why.
- **See your week, month and year** in a clear calendar.
- **Keep your life in balance.** The Wheel of Balance shows two layers:
  - green: how you rate 8 areas of your life (health, relationships, career and more);
  - burgundy: how many hours your plan gives to each area.

  The gap between them shows where your plan doesn't match what matters to you.
- **Get advice.** "AI insights" gives 2–3 short tips based on your wheel and your plan.
- **Use it anywhere.** The layout works on phones, tablets and desktops, and with a keyboard or screen reader.

## How it works

- **Interface:** React and plain CSS. All colors, fonts and spacing come from one file of design tokens, so one change updates the whole app.
- **Server:** FastAPI with a SQLite database.
- **AI:** Google Gemini. The assistant uses tools to create, move and delete tasks and to update the wheel.
- **Hosting:** Render (live app, Docker) and GitHub Pages (demo).

## Run it on your computer (Windows, PowerShell)

You need Python 3.12, Node.js and a Gemini API key from Google AI Studio.

```powershell
python -m venv .venv ; .venv\Scripts\Activate.ps1 ; pip install -r requirements.txt
copy .env.example .env      # add your GEMINI_API_KEY to this file
cd ui-kit ; npm install ; npm run build:server ; cd ..
python main.py              # open http://127.0.0.1:8000/
```

To see all interface components in Storybook: `cd ui-kit ; npm run storybook`, then open http://localhost:6006.

## Project structure

```
main.py, core/, models/, routers/, services/   server and AI assistant
ui-kit/                                        interface: components, screens, Storybook
Dockerfile, .github/workflows/pages.yml        hosting
```

## Change the look

To change colors, fonts or corner radius across the whole app, see [`ui-kit/HOW-TO-CHANGE.md`](ui-kit/HOW-TO-CHANGE.md).
