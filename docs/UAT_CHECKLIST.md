# User acceptance checklist (pilot PC)

For: the project owner, on the installed office PC, with a second PC or phone on the office
network. Tick each line. Write the date, who checked, and anything odd in "Notes".
The browser tests (`npm run e2e:release`, `frontend/e2e/acceptance.spec.ts`) already ran
tests 1-11 automatically on the development PC; this list repeats them on the real PC.

Date: ____________  Checked by: ____________  PC name / address: ____________

## A. Internet disconnected (acceptance test 11)
Do this part first, and keep the internet off for all of B.
- [ ] Unplug the internet link only (or ask IT to block internet for this PC). The office network stays on.
- [ ] On the pilot PC, `ping 8.8.8.8` fails (no internet), and from a second PC `ping <pc-name>` works.
- [ ] Restart the pilot PC and sign in. After about two minutes `https://<pc-name>/api/v1/health` shows `{"status":"ok"}`.
- [ ] In the browser, press F12 > Network, tick "Disable cache", reload the sign-in page:
      every request goes to `<pc-name>` only. No red (failed) requests.
- [ ] Ask the assistant a question about an approved solution: it answers (the AI runs on this PC).

## B. The final acceptance tests (docs/PLAN.md)
- [ ] 1. The super admin creates an employee, a hardware admin, a software admin and an approver (Users page).
- [ ] 2. The employee raises a **Hardware** issue with a phone photo and a PDF.
- [ ] 3. The hardware admin (second PC) sees the bell count go up **without reloading** and opens both files.
- [ ] 4. The admin moves it to Resolved; the employee sees "has been resolved".
- [ ] 5. The admin writes a solution and sends it for approval: there is no Approve button for them. The approver approves it (password asked).
- [ ] 6. A second employee describes the same problem in other words: an "AI draft reply" appears on the admin's screen, naming the solution.
- [ ] 7. The admin edits and approves the draft; the employee reads it and downloads the attached document.
- [ ] 8. The employee answers "No, it is not fixed" with a reason: the complaint is Reopened.
- [ ] 9. An issue no solution covers (for example "the coffee machine leaks"): the admin sees "No approved solution is close enough", and no answer reaches the employee.
- [ ] 10. The second employee pastes the first employee's complaint address (`/complaints/<number>`): they get "not found". The same for a file link.
- [ ] 11. Part A above is done.
- [ ] 12. Backup and restore: run `deploy\backup.ps1`, then the practice restore
      `deploy\restore.ps1 -From backups\<date> -Database smartdesk_restore -UploadsTo restore-check\uploads`.
      It prints "Checksums OK" and "Restored into database 'smartdesk_restore' (N complaints)". Delete `restore-check\` afterwards.

## C. Practical checks
- [ ] The browser shows a padlock (IT's certificate), or the known test-certificate warning (note which).
- [ ] Sign-in works from two different PCs at the same time.
- [ ] A 20 MB file uploads; a 25 MB file is refused with a clear message.
- [ ] Dark mode, and the menu on a phone screen.
- [ ] Word and Excel reports download for a date range (SPIC).
- [ ] After restarting the PC, SmartDesk comes back by itself (task "SmartDesk").
- [ ] `logs\` holds the server logs; `backups\` holds today's backup.

## Notes
| # | What happened | Who fixes it | Done |
|---|---|---|---|
| | | | |

Signed off for the pilot: ____________  Date: ____________
