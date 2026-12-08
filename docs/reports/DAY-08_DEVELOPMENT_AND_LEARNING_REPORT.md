# Day 8: development and learning report

## Day 7 gaps tested

- **Real Office and PDF:** Word, PowerPoint and Excel created real files; they went through the app and came back byte for byte the same. Word, Excel, PowerPoint and the Windows PDF engine opened every download and both reports.
- **Virus scanning:** Found two real problems: a virus test file crashed the upload (error 500) and a virus hidden inside a PPTX was stored. Now every upload is scanned by Windows Defender; flagged files are refused and written to the audit log. If the scanner cannot run, the upload is refused (fail closed).
- **Second computer:** All browser tests passed through the PC's network address (10.240.20.x), not only 'localhost'. A real second device is a manual check: docs/MANUAL_TESTS.md.
- **Screen reader:** Found: every page had the same tab title and a page change was not announced. Fixed: the title follows the page heading and focus moves to it. A real Narrator check is in docs/MANUAL_TESTS.md.

## What was built

- **One AI file:** backend/app/ai/ai_client.py is the only file that talks to Ollama (rule 9). A test fails if any other file tries.
- **Meaning search:** Approved solutions and their documents (PDF, DOCX, PPTX, TXT) are cut into pieces and turned into meaning vectors (bge-m3). Search finds the same meaning in other words, also Hindi. Keyword search still works when the AI is off.
- **AI draft per complaint:** A background worker finds the closest approved solutions and asks llama3.1:8b to write a reply that names its sources like [1].
- **No match, no answer:** If no approved solution is close enough (0.58), the model is not even asked and the team is told to handle it (rule 7).
- **Human approval:** The team admin reads, edits and approves the draft. Only then does the employee see it; the complaint becomes Resolved and the employee answers 'Is it fixed?' (rule 6).
- **Employee answer:** 'Answer from the support team' card with the approved text and the solution documents to download.
- **Self-help and suggestions:** Employees search approved solutions in their own words; the text is shown exactly as approved. While typing a new issue, matching solutions are suggested (optional feature).
- **Staff assistant:** A chat for staff that answers only from approved solutions of their teams, with source cards. If nothing fits it says 'I will not guess'.
- **Photo text (OCR):** Text in complaint photos is read with Tesseract (English and Hindi) and given to the AI as data (optional feature).

## Measured

- Meaning search, one question: about 0.4 seconds
- AI draft, after the model is loaded: about 10-20 seconds
- First AI reply after a pause (model loading): about 8 seconds extra
- Right match score (English and Hindi): 0.63 - 0.72
- Unrelated question score: 0.37 - 0.50 (cut-off 0.58)

## Viva questions

- Q1. **Why is there only one file that talks to Ollama?** Rule 9. One place to change the model, set timeouts, and check what is sent. A test fails if any other file talks to Ollama.
- Q2. **What is an embedding?** A list of 1024 numbers that describes the meaning of a text. Texts with similar meaning have similar numbers, so 'paper stuck in the printer' finds 'Printer paper jam' even with different words, and also in Hindi.
- Q3. **What is cosine similarity and the 0.58 cut-off?** A score from 0 to 1 for how close two meanings are. We measured right matches at 0.63-0.72 and unrelated ones at 0.37-0.50, so 0.58 separates them. Below it the AI writes nothing.
- Q4. **What is RAG?** Retrieval-augmented generation: first find the right approved solutions, then give only those to the model as numbered sources and ask it to answer from them. The model does not answer from its own memory.
- Q5. **How do you stop the AI from inventing an answer?** Three ways: no close solution means the model is not asked; the model must cite a given source or say NO_ANSWER; and a person approves every reply before the employee sees it.
- Q6. **What is prompt injection and how is it handled?** Text that tries to give the AI orders, for example 'ignore your rules'. Employee text is put in marked blocks as data, its < and > are replaced so it cannot close a block, the rules tell the model to ignore it, and a person still approves the reply.
- Q7. **How can a retired or draft solution never be used?** Every search query checks that the version is approved and the solution active, at the moment of searching. Old pieces may still be stored, but they can never be found.
- Q8. **Why does the AI work in the background?** On this PC a reply takes 10-30 seconds. The complaint is saved at once; a worker thread writes the draft and the admin is notified when it is ready.
- Q9. **What happens when Ollama is switched off?** Complaints are still saved. Search falls back to keywords. Drafts wait and retry five times, then show 'failed'. The chat says the AI is not reachable.
- Q10. **Why do employees get self-help instead of a chat?** Rule 6: no AI-written text reaches an employee before an admin approves it. Self-help shows approved solution text exactly as the approver approved it.
- Q11. **Why does a virus check fail closed?** If the scanner cannot run, we cannot know the file is safe, so it is refused. Letting it through would make the check pointless exactly when it is broken.
