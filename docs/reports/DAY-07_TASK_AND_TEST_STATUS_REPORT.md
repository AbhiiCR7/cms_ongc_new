# Day 7: task and test status report

## Tasks

- Solutions, versions, documents: done
- Independent approval and step-up password: done
- Retire, restore, keyword search: done
- Approvals list, Contact Us, About, Docs: done
- Docs: API v0.7, DECISIONS 20-27, SECURITY: done

## Tests

- Backend (pytest): 287 passed (236 before + 51 new)
- Browser (Playwright, Chromium): 67 passed (59 before + 6 Day 7 + 2 accessibility)
- Migration 0007: up, down to 0006 and up again; models match the migration
- Type check and lint: clean

## Problems found and fixed

- A team 'uncertain' was accepted for a solution and answered 403. It now answers 422 because solutions only have hardware and software.
- Two small mistakes of mine while writing (a garbled web address in two places) were caught by reading the code and fixed before they ran.
- A Day 4 browser test was already fragile: the Queue checkbox label contains the words 'Action by', so the test could grab the wrong element. It now waits for the complaint page and uses the exact label.
- A Day 7 browser test matched the same sentence twice (the page and the live pop-up). It now matches the exact 'Reason: ...' line.

## Not done / not tested

- Edge and Firefox for Day 7 (Chromium only today).
- Opening the attached DOCX, PPTX and PDF files in real Office or a PDF reader; only the file checks were tested.
- Malware scanning of documents (needs an approved scanner).
- A real second computer, a screen reader.
- Linux: parked on branch fix/linux-release-tests until you say to switch.
