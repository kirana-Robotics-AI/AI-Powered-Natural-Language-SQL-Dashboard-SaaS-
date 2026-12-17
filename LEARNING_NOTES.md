# Lesson 1 · Trace one request

An entry point is the file that starts an application. Engineers trace from it to understand which code actually runs. For example, if a sales analyst sees a login page instead of a dashboard, start with the page's access check.

Read app.py in order.

- Line 4 imports ask_db. Importing the function does not run a question.
- Line 10 prepares the account table before anyone signs in.
- setdefault initializes missing session values while preserving existing values.
- The login condition runs when logged_in is false.
- Line 35 requests a fresh pass after successful login. The saved flag changes which block runs.
- Line 50 ends the current pass for visitors still in that block.
- Line 172 hands the question and engine to ask_db only after the query action.

## One practical task

From github-baseline run this read-only PowerShell command.

```powershell
Select-String -Path .\app.py -Pattern 'logged_in|st.rerun|st.stop|ask_db'
```

If the path fails, check Get-Location. If no matches appear, verify git rev-parse --short origin/main begins with ebdaa6a. Send the line numbers and explain why a signed-out visitor cannot reach the query button through this page.

Recall what persists after a rerun. Interview question — why should a database enforce permissions even when a page checks login?

APP-01 · React handles user interactions. FastAPI enforces access rules. Change GROUP BY month to GROUP BY region and select region in the sample query. Compare four regions with twelve months.

APP-03 · Equal row counts can hide join errors. Compare left keys x,y with right keys x,x. The inner join returns two rows but loses y.
