# Day 9: development and learning report

## Security review

- **Who can see what:** Every AI address checks the person on the server. Employees get 'forbidden' on drafts and only ever see text an admin approved. Staff see only their own teams. No problem found.
- **Only approved knowledge:** Every search checks 'approved version of an active solution' at the moment of searching. No problem found.
- **Hostile documents (fixed):** A Word 'zip bomb' or a PDF built to be slow could freeze the AI worker. Now documents are read in a separate small program that is stopped after 60 seconds.
- **Huge photos (fixed):** A photo with 50 million pixels could use all memory in the text reader (OCR). Now only the size is read first; very large photos are skipped.
- **Endless retries (fixed):** A draft that crashed the server could be retried forever. Now it is given up after 5 tries and shown as 'failed'.
- **Flooding (fixed):** One person could raise hundreds of complaints and fill the AI queue. Now at most 20 per person per hour; the screen explains why.
- **Prompt blocks:** The text from attached files is now cleaned a second time before it goes to the AI (defence in depth).

## AI evaluation

- Complaints tested: 42: 32 with a right solution (4 in Hindi), 10 with none
- Right solution found first: 31 of 32
- Unrelated complaints refused: 10 of 10 (highest score 0.546, cut-off 0.58)
- Drafts written at 0.58: 29, none citing a wrong solution
- Sent to the team instead: 13 (10 unrelated + 3 hard ones such as 'mail program crashes')
- Decision: Keep 0.58. 0.56 gives the same result; 0.54 lets an unrelated one through

## Load test

- Requests (50 people, 5 rounds): 1,103 with 0 errors in all three runs
- Normal pages, before the fix: 0.8-1.4 s typical, slowest 7.7 s
- Normal pages, after the fix: 0.41-0.57 s typical, slowest 1.8 s
- Search while 100 drafts are written: 3.5-4 s (0.8 s on a quiet server, 300 solutions)
- Staff assistant: 4.5 s, all 20 answered after the second fix
- 100 AI drafts: all finished in about 6 minutes, none lost
- 300 solutions read for search: about 3.5 minutes

## Viva questions

- Q1. **What is hardening?** Making a working system safer and sturdier before release: looking for ways to misuse it, testing it under load, proving backups work, and fixing what we find.
- Q2. **What is a zip bomb?** A small file that becomes huge when unpacked (Word and PowerPoint files are zip files). Reading it can fill all memory. We read documents in a separate program with a time limit, so only that program suffers.
- Q3. **Why read files in a child process?** If a hostile file makes the reader hang or crash, we can stop that process after 60 seconds. The main server and the AI worker keep running.
- Q4. **What did the load test find?** No errors, but pages got slow while the AI was busy, because waiting searches held all the server threads. Limiting how many may wait fixed it.
- Q5. **What is a thread pool?** A fixed group of workers (40 here) that handle requests. If many of them wait for something slow, new requests must queue even if they are quick.
- Q6. **Why fall back to keyword search instead of waiting?** A quick keyword answer is better than a slow perfect one. The screen says meaning search was busy, and the person can search again.
- Q7. **How did you choose the 0.58 cut-off?** With 42 test complaints: every cut-off from 0.50 to 0.70 was counted for right answers, wrong answers and misses. 0.58 gave zero wrong drafts and missed only 3 hard ones.
- Q8. **What is precision versus recall here?** Precision: when the AI answers, is it right? Recall: how many answerable complaints get an answer? We prefer precision, because a wrong answer is worse than sending the complaint to a person.
- Q9. **How do you prove a backup works?** By restoring it. We restored into a separate database, compared every table and file, and used the app on the copy. A backup that was never restored is only a hope.
- Q10. **What is a checksum and why keep one?** A fingerprint (SHA-256) of a file. If one bit changes, the fingerprint changes. The restore refuses a damaged backup.
- Q11. **What does axe do?** An automatic accessibility checker with about 90 WCAG rules. It runs in every browser test, light and dark. It cannot replace a person with a real screen reader.
- Q12. **Why a limit of 20 complaints per hour?** Each complaint starts AI work. Without a limit one person (or a script) could fill the queue so real complaints wait. Real users raise far fewer.
