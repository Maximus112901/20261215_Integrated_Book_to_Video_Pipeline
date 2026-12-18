# ADR 0030: Claude signs case-scene likeness records

Status: accepted. Date: 2026-12-04. The owner chose this and approved the plan that day. Amends ADR 0029 (the likeness record of a case scene). FR-43.

## Context
ADR 0029 needs an `[asset.likeness]` record for each case scene, signed by the owner. A book with six mysteries needs six. The owner finds that tedious and asked to automate it. Offered a one-step signing command for the owner, no per-scene record, or Claude signing, the owner chose Claude signing and was told its cost: no person checks each scene for look-alikes.

## Decision
- `checked_by` takes `owner` or `claude`. `claude` counts for a case scene (`scene` scope) only.
- The character master (ADR 0029) and a composition cover (ADR 0028) still need `owner`. The gate refuses `claude` on both.
- An agent never writes or edits an owner's record. It signs a scene only through `sign_scene.py`, which writes `claude`, refuses an entry that already has a record, and writes into a candidates folder only.
- **The fixed check**, one scene at a time. `compared_with` names what each step looked at and found:
  1. Read the draft PNG, and the trace at its printed width.
  2. Compare the scene with the character master. Only our character may appear as a person.
  3. Look for logos, text, known characters, real landmarks, famous artworks and trade dress.
  4. Run one web search on the scene's description. The query holds no owner data.
- `result` stays `unlike`. Claude changes or drops a scene that reads like something else, or that it is unsure of. It never records such a scene.
- **Unchanged:** the spoiler read and the owner's approval of the pages before install. The build report says `likeness checked by claude`. The images disclosure stays YES [1].

## Alternatives rejected
- **A signing command for the owner:** keeps a person's check, but still asks for a decision on each scene. The owner passed over it.
- **No record for a scene:** nothing written would show that any check ran.
- **Claude writing `owner`:** a false record.
- **An automatic similarity score:** already rejected in ADR 0028 [89]. It needs a set of works to compare against and a new dependency.

## Trade-off accepted
- No person looks for look-alikes in a scene. The owner's page approval is a look at the pages, not a likeness search.
- KDP makes the publisher responsible for verifying AI content and its rights [1]. A record signed by Claude does not move that responsibility from the owner.
- Claude both makes the pictures and checks them. The check is not independent.
- A model's eye and one web search can miss a copy, mostly a partial one [94], [95]. A flaw found later may touch every book of the series.

## Sources and gaps
[1] KDP Content Guidelines, reread 2026-12-04. [94] Xu et al., vision-language models and image copyright. [95] Di et al., partial memorization. [96] U.S. Copyright Office, AI page. [86]-[88] as recorded earlier, not reopened: image models can copy training data.

Gaps:
- No source read shows that Claude, or any vision-language model, finds look-alikes reliably. [94] reports the opposite kind of error for the models it tested: some non-infringing images were judged infringing. Neither error rate is known for our check.
- [95] concerns automatic detection methods, not eye checks. It is a loose analogue.
- [1] states no human review of images as a requirement, and does not say how to verify rights.
- [96] states no guidance on whether an AI output infringes. Its linked reports were not opened for this record.
- [94] and [95] were read as abstracts only. The four-step check is our own judgement.

## Amendment 1: posed scenes with kit figures (2026-12-19)

A posed scene (ADR 0040) may show suspects from a suspect kit beside the character. Step 2 of the fixed check then reads: compare each figure with the character master or with its kit figure. Only our character and our own kit figures may appear as people. The rest of the check, the records that need the owner and the disclosure do not change.
