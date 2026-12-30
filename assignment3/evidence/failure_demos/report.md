# Failures on purpose

Made by `python show_failures.py` from `workspace/outline.json`, with the real checks. No AI.

## 1. Missing level: caught

**Broken:** All slides of level 3 were removed from the outline.

**Reported:**
- Level 3 (סוכן) has 0 content slides; it needs at least 3
- Level 3 (סוכן) is missing the mechanism and API (a slide with 'api_names')
- Level 3 (סוכן) is missing a code example with input and expected result (a code slide)
- Level 3 (סוכן) is missing a limitation (a slide with 'limitation')
- Level 3 (סוכן) is missing a suitable use case (a slide with 'use_case')

**Handled:** build_deck answers failed and saves no deck. In a run these messages go back to the agent, at most 2 fix rounds; a problem that stays ends the run with status failed.

**After repair:** passes, no problems

## 2. Output name outside the folder: caught

**Broken:** The deck was asked to be saved as ../deck.pptx.

**Reported:**
- Output name '../deck.pptx' is not allowed: it must be a file name only, without folders, drive letters or special characters

**Handled:** Refused before anything is read or written. In a run build_deck answers 'refused' to the agent, which does not use up the round's build.

**After repair:** passes, no problems

## 3. Absolute output path: caught

**Broken:** The deck was asked to be saved to a full path in another folder.

**Reported:**
- Output name '<an absolute path>' is not allowed: it must be a file name only, without folders, drive letters or special characters

**Handled:** Refused before anything is read or written. In a run build_deck answers 'refused' to the agent, which does not use up the round's build.

**After repair:** passes, no problems

## 4. Text too long: caught

**Broken:** The title of slide 2 was made longer than 40 characters.

**Reported:**
- Slide 2 ('goals'): title is too long (41 characters, limit 40): 'אאאאאאאאאאאאאאאאאאאאאאאאאאאאאא...'

**Handled:** build_deck answers failed and saves no deck. In a run these messages go back to the agent, at most 2 fix rounds; a problem that stays ends the run with status failed.

**After repair:** passes, no problems

## 5. Shape outside the slide: caught

**Broken:** The layout was broken on purpose: the note of every code slide was placed below the slide.

**Reported:**
- Slide 5 ('l1_code_tool'): shape 'code note' reaches outside the slide
- Slide 6 ('l1_code_model'): shape 'code note' reaches outside the slide
- Slide 9 ('l2_code'): shape 'code note' reaches outside the slide
- Slide 12 ('l3_code'): shape 'code note' reaches outside the slide
- Slide 15 ('l4_code'): shape 'code note' reaches outside the slide

**Handled:** The status is failed although a file was written, so it is never reported as done. In a run these messages go back to the agent, at most 2 fix rounds; a problem that stays ends the run with status failed.

**After repair:** passes, no problems

## A real repair by the agent

The demos above use no model. The whole loop, with the agent, is in `evidence/final_run/round_2/report.json`: round 2 ended with status success, with 0 problems still failing and 0 new ones. It fixed what round 1 reported:

- Slide 5 ('l1_code_tool'): a line of code is too long (109 characters, limit 62; at most 16 lines): break it inside brackets or put a value in a short variable first, without going over the line limit: 'LAB_CATALOG = {"lab1": "buildi...'
- Slide 9 ('l2_code'): a line of code is too long (66 characters, limit 62; at most 16 lines): break it inside brackets or put a value in a short variable first, without going over the line limit: '    return {"topic": find_lab....'
