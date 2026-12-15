# Brief: redesign the series detective from candidate c33

Status: done 2026-12-04. The owner signed the likeness record. Result: `puzzlebook/assets/characters/auburn-curls/` ([ADR 0029](../decisions/0029-series-character-and-case-scenes.md), amendment).

## Reference
`tools/comfy/spike_a2/sheet-candidates.png`, third row, third column: `m_flat_c33` (seed 3123, FLUX.2 klein 4B fp8, 512 × 768; its prompt is in `tools/comfy/spike_a2/jobs-candidates.json`). These files are not in git.

## Owner's brief (verbatim)
> Using the provided character design sheet as reference, develop an original female detective character based primarily on **`m_flat_c33` (third row, third column)**.
>
> Preserve the appealing qualities of the reference while making the character visually distinctive and independent from famous or recognizable fictional female detectives.
>
> **Design direction:**
> - **Hair:** Keep the naturally curly auburn/red hairstyle. Use original styling and silhouette.
> - **Outfit:** Retain the general concept of a long purple coat, but introduce a distinctive cut, tailoring, collar, and silhouette.
> - **Gloves:** Consider replacing the bright red gloves with burgundy, dark brown, or another complementary color.
> - **Accessories:** Introduce subtle detective-related accessories, such as a field notebook, compact camera, distinctive shoulder bag, or investigative tools.
> - **Face:** Develop original facial features, proportions, and expressions rather than relying on recognizable character designs.
> - **Overall aesthetic:** Maintain a clean, approachable, stylized 2D vector illustration suitable for a recurring character in a detective-themed project.
>
> **Originality and similarity constraints:**
> - Do not imitate or recreate any existing fictional detective.
> - Avoid recognizable combinations of clothing, accessories, hairstyles, colors, and silhouettes associated with famous female detectives.
> - Do not use Sherlock Holmes-inspired visual elements, deerstalker hats, or stereotypical Victorian detective styling.
> - Avoid distinctive costume elements associated with established literary, television, film, or game characters.
> - Treat the reference as general artistic inspiration, not a template to reproduce exactly.
>
> **Output requirements:**
> - Produce a polished, original character design.
> - Use a neutral, solid background.
> - Show the character in a full-body, front-facing standing pose.
> - Maintain consistent proportions, clean outlines, and clearly defined clothing details.
> - Ensure the design can serve as the visual identity of an original fictional detective.
>
> The priority is **character originality and a distinctive visual identity**, not merely changing the colors or accessories of the reference.

## To settle when the work starts
- **ADR 0029** names a different character (`silver-bun`, from c1). A new pick needs an amendment before A4.
- **Pose test:** the 6-pose result in ADR 0029 covers c1 only. The new design needs the same test.
- **Greys:** the trial passed over c3 because most seeds had no face and the coat lost detail in grey.
- **Outlines:** "clean outlines" can mean crisp shape edges or drawn lines. The flat style and the interior art have no outlines.
- **Image prompts** name no existing character or brand. The similarity limits are checked by eye and by the owner's search.
