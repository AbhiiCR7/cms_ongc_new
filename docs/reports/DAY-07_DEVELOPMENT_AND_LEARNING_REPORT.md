# Day 7: development and learning report

## What was built

- **Solutions with versions:** A solution is a reusable fix. Its words live in numbered versions: draft, waiting for approval, approved (live), sent back, or replaced. Only the author sees a draft.
- **Independent approval:** A different person, the approver, must approve before a version counts. The author cannot approve their own, and the super admin has no bypass. The database refuses it too.
- **Password again (step-up):** Approving and retiring ask for your password again, so a stolen open session alone cannot publish knowledge. Wrong tries are limited like sign-in.
- **Frozen versions:** Once sent for approval a version never changes. To change the words you start a new version, which needs a new approval.
- **Retire and restore:** Retire hides a solution from search (reason and password needed). Nothing is deleted. Restore starts a new version that must be approved before it is live again.
- **Documents:** PDF, DOCX, PPTX and TXT can be attached to a draft (5 per version). The content must match the file type. Old .doc and .ppt are refused.
- **Search:** Words must all appear. Only approved versions of active solutions are found: never drafts, waiting, sent-back, replaced or retired ones.
- **Contact Us, About, Docs:** Contact Us is editable by the super admin. About and Docs are plain help pages that invent no policy; Docs shows only the topics for your role.

## Who may do what

- Employee: no access to solutions (they read approved answers through their own complaint from Day 8)
- Hardware / software admin: write and retire solutions of their own team only; other teams answer 'not found'
- Approver: sees both teams, approves or sends back, never writes, never approves their own
- Super admin: writes in both teams, retires, edits Contact Us, cannot approve (no bypass)

## Files

- `backend/app/knowledge/router.py`: solutions, versions, documents, approve, reject, retire, restore, search
- `backend/app/knowledge/access.py`: who sees which solution and version
- `backend/app/knowledge/contacts.py`: Contact Us list
- `backend/app/auth/stepup.py`: asks for the password again with an attempt limit
- `backend/migrations/versions/0007_*.py`: tables solutions, solution_versions, solution_files, contacts and the new permissions
- `frontend/src/pages/Solutions.tsx`: search and list
- `frontend/src/pages/SolutionDetail.tsx`: versions and actions
- `frontend/src/components/knowledge/`: draft editor, review panel, retire form, version card
- `frontend/src/pages/Approvals.tsx`: the approver's list
- `frontend/src/pages/Contact.tsx, Info.tsx`: Contact Us, About, Docs

## Viva questions

- Q1. **Why is a version frozen after it is submitted?** The approver must approve exactly what they read. If the author could change the words afterwards, the approval would cover text nobody reviewed. So a change means a new version and a new approval.
- Q2. **How do you stop someone approving their own solution?** In three places: only the approver role has the right to approve, the code refuses when the approver is the author (own_solution), and the database has a constraint that a reviewer can never equal the author.
- Q3. **Why can the super admin not approve?** No automatic bypass of separation of duties. The super admin manages users and teams but cannot publish knowledge alone.
- Q4. **What is step-up authentication and why use it here?** The person types their password again for a sensitive action. An unattended open browser or a stolen session then cannot approve or retire. Wrong tries are counted like sign-in, so the password cannot be guessed here either.
- Q5. **What does the database itself guarantee?** Only one open (draft or pending) version and one approved version per solution, and the reviewer is never the author. Even a bug in the code cannot break these.
- Q6. **What is searchable, and what is not?** Only the approved version of an active solution. Drafts, waiting, sent-back, replaced and retired are never found, even by the super admin.
- Q7. **How does restore work?** Restore starts a new draft from the latest version. The solution stays hidden until an approver approves it. So bringing knowledge back is reviewed too.
- Q8. **Why can another team not see a solution?** Each team owns its knowledge. Asking for another team's solution answers 'not found', the same as a missing one, so nobody can discover what exists.
- Q9. **Why are old .doc and .ppt files refused?** They can hide macros and need an isolated converter. DOCX, PPTX, PDF and TXT are checked: the content must match the extension.
- Q10. **A new version keeps the documents. Where are they stored?** The stored file is shared by the versions; only the link is copied. Removing a document from a draft never removes it from an approved version.
- Q11. **Why does approving a solution not resolve the complaint?** You decided to keep knowledge separate from tickets. Writing a good solution and closing a complaint are different jobs and different approvals.
