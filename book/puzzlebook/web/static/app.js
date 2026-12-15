// Copy buttons. Delegated, so they keep working after htmx swaps the page body.
document.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-copy]");
  if (!button) return;
  const source = document.querySelector(button.dataset.copy);
  try {
    await navigator.clipboard.writeText(source.value);
    button.textContent = "Copied";
  } catch {
    // Clipboard access can be refused; selecting the text lets the owner press Ctrl+C.
    source.focus();
    source.select();
    button.textContent = "Press Ctrl+C to copy";
  }
});

// Every action re-renders the whole book page, which would wipe text typed in the other forms.
// Before a request, remember fields the owner changed outside the sending form; put them back
// after the swap. The sending form is skipped: the server already re-renders what it needs there.
const keptFields = new Map();
const fieldKey = (field) => `${field.form.id || field.form.getAttribute("action")}|${field.name}`;
const editedFields = (sender) =>
  [...document.querySelectorAll("#book-main form input[name], #book-main form textarea[name]")]
    .filter((field) => !field.readOnly && field.type !== "hidden" && field.form !== sender)
    .filter((field) => field.value !== field.defaultValue);

document.addEventListener("htmx:beforeRequest", (event) => {
  keptFields.clear();
  const sender = event.detail.elt.closest("form");
  for (const field of editedFields(sender)) keptFields.set(fieldKey(field), field.value);
});

document.addEventListener("htmx:afterSwap", () => {
  for (const field of document.querySelectorAll("#book-main form input[name], #book-main form textarea[name]")) {
    const kept = keptFields.get(fieldKey(field));
    if (kept !== undefined) field.value = kept;
  }
  keptFields.clear();
});

// Slug follows the title until the owner edits the slug box. The rule lives on the server.
const titleBox = document.querySelector("[data-slug-url]");
const slugBox = document.querySelector("#slug");
if (titleBox && slugBox) {
  let touched = slugBox.value !== "";
  let timer;
  slugBox.addEventListener("input", () => { touched = slugBox.value !== ""; });
  titleBox.addEventListener("input", () => {
    if (touched) return;
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const response = await fetch(`${titleBox.dataset.slugUrl}?title=${encodeURIComponent(titleBox.value)}`);
      if (response.ok && !touched) slugBox.value = await response.text();
    }, 300);
  });
}
