# Real-names research prompt

The owner pastes this into an outside chatbot, fills the three `[...]` blocks from the book's brief, and checks every source. The app makes no call. Fill the placeholders with story facts only. Put no personal data in it.

The owner saves the checked result as the book's real-names list (see [book-flow](SKILL.md), content stage). The list is the owner's file. An agent never writes or edits it.

```text
You are helping me check a fictional murder mystery book for accidental
resemblance to real people, real events and real cases. Use deep research
and open primary sources. Do not answer from memory.

BOOK
- Setting: [for example: a 1920s ocean liner]
- Era: [for example: 1920 to 1935]
- Country or region of the story: [for example: United Kingdom]
- Roles in the cast: [for example: purser, captain, chef, pianist, steward]
- Places in the story: [for example: galley, library, ballroom, casino, bridge]
- Weapons and items in the story: [for example: rope, wrench, trophy]
- Motives in the story: [for example: debt, envy, fear]

TASK
Find real names and real cases that a reader could mistake for this story.
Search these groups:
1. Real murders, disappearances and trials in this setting and era.
2. Real ships, buildings, hotels, trains or institutions that match the
   places in the story.
3. Famous people of that era who held the same roles.
4. Famous fictional detectives, mysteries and characters set in the same
   world. They may be trademarked or copyrighted.
5. Real brands and trademarks that match the items.
6. Combinations that would identify one real case. Example: the same role,
   place, weapon and motive together.

RULES
- Use only sources you opened. Give the URL for each entry.
- Mark each entry as CONFIRMED (a source states it), or UNSURE (you could
  not verify it). Never present an unsure entry as confirmed.
- Do not invent names or cases. If you find nothing for a group, write
  "none found" for that group.
- Use plain, short sentences.

OUTPUT
Write one plain text file. Use exactly these rules:
- One entry per line.
- A line that starts with # is a comment. Put group titles in comments.
- Entry format: NAME | KIND | STATUS | SOURCE URL
- KIND is one of: person, case, place, fictional, brand, combination
- STATUS is CONFIRMED or UNSURE
- For KIND combination, write the parts joined by + in NAME.
  Example: Purser+Rope+Debt

After the file, add a short list of anything you could not check, and any
group where you found no sources.
```

## After the answer

1. Open each source. Delete every entry you cannot confirm.
2. Save the file as `assets/books/<slug>/real-names.txt`.
3. Read the mysteries yourself. A list catches only the names on it.
