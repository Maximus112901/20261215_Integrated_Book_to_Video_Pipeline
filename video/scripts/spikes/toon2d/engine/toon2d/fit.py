"""Card and speech text: wrap words to a width and pick the largest size that fits a box."""
import functools

from .text import draw_text, text_width


def wrap(text, size, width):
    lines = ['']
    for word in text.split():
        longer = (lines[-1] + ' ' + word).strip()
        if text_width(longer, size) <= width or not lines[-1]:
            lines[-1] = longer
        else:
            lines.append(word)
    return lines


@functools.lru_cache(maxsize=256)             # the same card is drawn on hundreds of frames
def fit(texts, width, height, sizes=range(64, 29, -2)):
    """The largest text size whose wrapped lines fit the box, the wrapped lines and their height."""
    for size in sizes:
        blocks = [wrap(text, size, width) for text in texts]
        tall = sum(len(block) for block in blocks) * size * 1.22 + (len(blocks) - 1) * size * 0.4
        if tall <= height and all(text_width(line, size) <= width for block in blocks for line in block):
            return size, blocks, tall
    raise ValueError('the card text does not fit its box: shorten it')


def centred(cv, words, x, y, width, height, colour, sizes=range(64, 27, -2)):
    """Words at the largest size that fits, centred on (x, y)."""
    size, blocks, tall = fit((words,), width, height, sizes)
    for i, line in enumerate(blocks[0]):
        draw_text(cv, line, x, y - tall / 2 + size * 0.95 + i * size * 1.22, size, colour)
