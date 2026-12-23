# To do

Work set aside for later, in this order. The larger roadmap is in [project_plan.md](project_plan.md).

- [x] **Compare `qwen3:8b` with the current model.** Done on 23 December 2026: not better, over three times slower, and deleted. See [Choosing a Model](backend/README.md#choosing-a-model).
- [ ] **Close two gaps in the check for false events** (`backend/app/services/event_service.py`). Both let false claims into a test recap of *Pride and Prejudice* to chapter 20.
  - It misses a proposal without "to": "Darcy, who later proposes, but she accepts". This came from the chapter 18 summary, where he only asks for a dance, so the check for dances has to catch it too.
  - It takes any nearby talk of marriage as support for an engagement: "Elizabeth is now engaged to Mr. Collins", when she had refused him.
- [ ] **Search a local copy of the catalogue.** Gutendex is slow and times out. Project Gutenberg offers its full catalogue as a download, so the search can run on this computer.
- [ ] **Better scene settings in diary-style books.** The line that says where the last scene takes place is often wrong in books made of letters and diaries, such as *Dracula*.
