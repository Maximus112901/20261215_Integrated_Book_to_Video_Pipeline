# ADR 0009: Profanity screen with better-profanity

Status: accepted (owner approved library plus owner file, 2026-11-18). Date: 2026-11-18.

## Context
FR-31 needs a profanity screen on word lists. The owner chose a library over a hand-kept file. The validator in `content/wordlists.py` already takes screens as callables (`word -> reason | None`), so the library plugs in without touching the validator. Our input is short: one word or a short phrase, checked in its display form ("CANDY CANE") and its grid form ("CANDYCANE"). Adding it is a new dependency, so it is a Decision.

## Decision
Add **better-profanity** 0.7.0, pinned. Use it as a screen over each word of the display form and over the grid form. Keep an owner file (`profanity.txt`, path in `config.toml`, like the trademark file): `word` blocks an extra word, `-word` allows one the library flags. The owner file is the fallback the owner asked for: it works with no library change, and it covers what the 2020 list misses. It is applied with the library's `whitelist_words` and `add_censor_words`; `custom_words` is not used because it replaces the library's list. A hit is an error the owner sees; nothing is removed or replaced silently.

## Alternatives rejected
- **alt-profanity-check** [3]: a scikit-learn model that scores text. It needs scikit-learn and joblib (large for one screen), says its predictions can be wrong, and is trained on sentences, not single puzzle words. A score gives no reason to show the owner.
- **Owner-kept file only, seeded from LDNOOBW** [4]: no dependency and fully ours. Not used alone because the owner chose a library; the owner file is kept next to it. Seeding it from LDNOOBW would need CC-BY attribution, and its authors call the list subjective, so it starts empty.
- **Substring matching of any list:** flags innocent words (the Scunthorpe problem); the library matches whole tokens, which suits word lists.

## Trade-off accepted
- The last release is from 2020 [2]. Its README reports a performance issue in 0.7.0 and advises 0.6.1 [2]; our lists are a few hundred words, so we expect it to be irrelevant, but we have not measured it.
- Its list (836 entries when counted) includes mild words ("hell", "damn", "poop"). For a general puzzle book that is cautious; the whitelist file lets the owner allow one.
- It is a word list, so it misses spellings it does not hold [2]. It reduces the risk; it does not remove it. The owner still reads each list.

## Sources and gaps
[2] better-profanity, PyPI page and GitHub README (MIT; matching, whitelist and custom-list API; 0.7.0, Nov 2, 2020). [3] alt-profanity-check README (model, dependencies, stated limits). [4] LDNOOBW README (CC-BY-4.0; "subjective"). All accessed 2026-11-18.
Gaps: no paper or standard was found for profanity filters in word lists. A search turned up an academic article on filter false positives, but its PDF did not open as text, so it is not cited. The Scunthorpe problem is not cited either (only secondary pages were found). Offline use is not stated by the better-profanity page; we expect it, since it holds a local list, and the install and the tests ran here without a network call from the library, but that is not a proof. The 0.7.0 performance issue is quoted, not tested.
