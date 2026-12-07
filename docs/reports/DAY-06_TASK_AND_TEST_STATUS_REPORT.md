# Day 6: task and test status report

## Tasks

- Notifications (saved, live, bell): done
- Employee confirms fixed or reopens: done
- Excel and Word reports (SPIC): done
- Docs API v0.6, DECISIONS 13-19, SECURITY: done

## Tests

- Backend (pytest): 236 passed (186 before + 23 notification + 27 report)
- Browser (Playwright, Chromium): 59 passed (50 before + 7 Day 6 + 2 accessibility)
- Migration 0006: upgrade, downgrade to 0005, upgrade again: works
- Type check and lint: clean

## Problems found and fixed

- The bell's hidden announcement area used role=status, the same as page messages, and broke two Day 2 tests. Fixed: it uses aria-live only.
- After answering 'No', the new message 'Not fixed: ...' only appeared after a reload. Fixed: the message list reloads when the complaint's version changes.
- The unread badge had contrast 2.03 in dark mode (needs 4.5). Found by the accessibility test. Fixed with the theme's primary colour pair.
- One of my own tests read the bell before it loaded. Fixed: the test takes the count from the API.

## Not done / not tested

- Edge and Firefox for Day 6 (Chromium only today).
- A second real computer, a screen reader, opening the reports in real Microsoft Office (they were read back with python-docx and openpyxl).
- Many server machines at once; report speed with thousands of rows.
- Linux: parked on branch fix/linux-release-tests until you say to switch.
