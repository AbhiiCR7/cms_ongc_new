# Day 6: development and learning report

## What was built

- **Notifications:** Every important change now tells the right person. They are saved (so the bell shows read and unread) and also pushed live to the open browser.
- **Live updates:** A WebSocket is a phone line that stays open. The server uses it to say 'something new arrived', and the browser then asks for the list again.
- **Is it fixed?:** When support marks a complaint Resolved, the employee sees 'Did this solve your problem?'. Yes closes it. No reopens it and needs a reason of 5+ characters.
- **Reports:** Support staff pick two dates and download Excel (a Summary sheet plus one sheet per issue type, even empty ones) or Word (complaints and action taken). SPIC users only.

## Who is told what

- New complaint: the team that handles it
- Assigned to you / moved to your team: that person / that team
- Status change, resolved, closed, reopened: the employee, and the person working on it
- Message by support: the employee (and the person working on it)
- Message by the employee: the person working on it, or the whole team if nobody is
- Internal note: only the person working on it, never the employee

## Files

- `backend/app/notifications/service.py`: who is told what
- `backend/app/notifications/live.py`: pushes new events to open browsers (once a second)
- `backend/app/notifications/router.py`: list, read, read-all and the WebSocket
- `backend/app/complaints/feedback.py`: Yes / No answer on a resolved complaint
- `backend/app/reports/files.py`: builds the Excel and Word files
- `backend/app/reports/router.py`: checks permission, team, SPIC and dates, then downloads
- `backend/migrations/versions/0006_*.py`: tables notifications, outbox_events and permission reports.view
- `frontend/src/components/NotificationBell.tsx`: bell, list, live connection, toast
- `frontend/src/components/complaint/FeedbackPanel.tsx`: the Yes / No panel
- `frontend/src/pages/Report.tsx`: dates and download buttons

## Viva questions

Q1. **Why save a notification in the database if there is a WebSocket?** A WebSocket only reaches people who are online right now. The saved list is the truth: a person who was offline reads it when they sign in, so nothing is lost. The live push is only a shortcut.
Q2. **What is the outbox and why write it in the same transaction?** The outbox is a table of events waiting to be pushed. Writing it in the same transaction as the change means an event exists exactly when the change was saved. If the change is rolled back, no one is told about something that did not happen.
Q3. **How do several server processes all deliver live events?** Every process looks at the outbox once a second, reads all new events and sends only those for people connected to it. No Redis or extra software is needed.
Q4. **How do you stop another website from opening our WebSocket with the user's cookie?** The server checks the Origin header: the page must come from the same host. Otherwise the connection is refused (code 4403). With no valid session it is refused too (4401).
Q5. **Why does an open WebSocket not extend the session?** Otherwise a tab left open overnight would keep the session alive for ever. The live check only looks at the session and never refreshes 'last seen'.
Q6. **Why can only the owner answer 'Is it fixed?'** It is the employee's confirmation. A staff member answering for them would defeat the purpose. The server checks it; hiding the button is not security.
Q7. **Why does No need a reason?** So the support team knows what is still wrong. The reason is also saved as a message in the conversation.
Q8. **What is formula injection and how is it stopped?** A cell starting with = + - @ is run as a formula by Excel (for example a link that leaks data). Such text is stored with a leading apostrophe so it is shown as plain text.
Q9. **How are report dates handled?** Both days are included and counted in India time (Asia/Kolkata). 1 Dec 00:00 is included; 30 Nov 23:59 is not. We store UTC and convert.
Q10. **Who may download a report and what do they see?** People with the reports.view permission (team admins and super admin): SPIC complaints of their own teams only. Employees and approvers get 403. Each download is written to the audit log.
Q11. **Why did you not use Redis?** One machine with a few processes does not need it. The outbox table is simple and tested. If we ever need several machines, the same events can move to a broker.
