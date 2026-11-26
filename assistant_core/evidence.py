"""Resolve formatting-only quote differences back to original source spans."""

_PUNCTUATION = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2018": "'", "\u2019": "'",
                            "\u201c": '"', "\u201d": '"'})


def _formatted(text):
    chars, starts, ends = [], [], []
    for index, char in enumerate(text):
        char = " " if char.isspace() else char.translate(_PUNCTUATION)
        if char == " " and chars and chars[-1] == " ":
            ends[-1] = index + 1
        else:
            chars.append(char)
            starts.append(index)
            ends.append(index + 1)
    return "".join(chars), starts, ends


def source_span(quote, text):
    """Preserve words, case, negation and numbers; return exact original text.

    Only whitespace, curly quote glyphs and typographic hyphen glyphs differ.
    Dashes/minus signs, omissions, translations and paraphrases stay rejected.
    """
    quote = quote.strip()
    if not quote:
        raise ValueError("Empty source quote")
    if quote in text:
        return quote
    needle, _, _ = _formatted(quote)
    haystack, starts, ends = _formatted(text)
    start = haystack.find(needle)
    if start < 0:
        raise ValueError("Untraceable source quote")
    return text[starts[start]:ends[start + len(needle) - 1]]
