# To do

Work set aside for later, in this order. The larger roadmap is in [project_plan.md](project_plan.md).

- [x] **Compare `qwen3:8b` with the current model.** Done on 23 December 2026: not better, over three times slower, and deleted. See [Choosing a Model](backend/README.md#choosing-a-model).
- [x] **Search a local copy of the catalogue.** Done. See [Book Catalogue](backend/README.md#book-catalogue).
- [ ] **Close two gaps in the check for false events** (`backend/app/services/event_service.py`). Both let false claims into a test recap of *Pride and Prejudice* to chapter 20.
  - It misses a proposal without "to": "Darcy, who later proposes, but she accepts". This came from the chapter 18 summary, where he only asks for a dance, so the check for dances has to catch it too.
  - It takes any nearby talk of marriage as support for an engagement: "Elizabeth is now engaged to Mr. Collins", when she had refused him.
- [ ] **Better scene settings in diary-style books.** The line that says where the last scene takes place is often wrong in books made of letters and diaries, such as *Dracula*.
- [ ] **Questions about a book.** Tried on 26 December 2026 and taken out again, because it answered too few questions. The search it needs is ready and works well (see [Searching a Book](backend/README.md#searching-a-book)). The answers are the problem:
  - With `qwen3:4b-instruct`, 14 of 24 test questions were answered right, 2 in part and 8 not at all. "Who is…?" was the weakest, with 3 of 8. On *Dracula*, which the prompts were not tuned on, it was 2 of 8.
  - Without strict checks it answered more, but made things up from real quotes about something else.
  - To try next: show the closest passages instead of a written answer, since the search found the right one for 23 of 24 questions. Or use a better model for the answers.
