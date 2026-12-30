"""Which parts of a line are written in the other language.

The rules for English and program text inside a Hebrew sentence:
1. Hebrew letters belong to the sentence. So do brackets that hold Hebrew or have no partner.
2. Whatever stands together without a space is one word: f(g("x")), -5, C++, /skills/SKILL.md.
   A bracket inside quotes does not count.
3. Neighbouring words form one English part, with three exceptions:
   a sign standing alone (=, /, ->) joins only when there is English on both sides of it,
   a "(...)" standing alone joins only through such a sign,
   and a number that labels what follows stays out: "1:", or "4 - Deep Agent" at the start of the
   sentence or after a Hebrew word.
4. A "(...)" that stays alone keeps its parentheses in the sentence.
5. Punctuation at the end of an English part belongs to the sentence.
"""

import re

TOKEN_PATTERN = re.compile(
    # A hyphen right after a Hebrew letter joins a Hebrew prefix to an English word.
    r"(?P<hebrew>[\u0590-\u05ff]+|(?<=[\u05d0-\u05ea])-)"
    r"|(?P<space>\s+)"
    r"""|(?P<quoted>(?<![\u05d0-\u05ea])"[^"\u0590-\u05ff]*"|(?<![A-Za-z\u05d0-\u05ea])'[^'\u0590-\u05ff]*')"""
    r"|(?P<bracket>[()\[\]{}])"
    r"""|(?P<other>[^\s\u0590-\u05ff()\[\]{}"']+|["'])"""
)
# Hebrew inside code: up to the next English letter, quote or #. A quote between Hebrew letters is part of the word.
HEBREW_IN_CODE_PATTERN = re.compile("[\u0590-\u05ff](?:[^A-Za-z\"'\u0060#]|[\"'](?=[\u0590-\u05ff]))*")
CLOSING_BRACKETS = {")": "(", "]": "[", "}": "{"}
SENTENCE_PUNCTUATION = ".,:;!?"
LABEL_SEPARATORS = ("-", "–", "—", "·", "/", "->", "→")

Span = tuple[int, int]


def find_english_parts(text: str) -> list[Span]:
    """Start and end of every part of a Hebrew sentence that is read left to right."""
    parts = []
    for phrase in _group_words(text, _read_words(text)):
        start, end = phrase[0][0], phrase[-1][1]
        if len(phrase) == 1 and _is_in_parentheses(text, phrase[0]):
            inner = find_english_parts(text[start + 1 : end - 1])
            parts += [(start + 1 + left, start + 1 + right) for left, right in inner]
            continue
        while end > start and text[end - 1] in SENTENCE_PUNCTUATION:
            end -= 1
        if _has_letter_or_digit(text[start:end]):
            parts.append((start, end))
    return parts


def find_hebrew_parts_in_code(text: str) -> list[Span]:
    parts = []
    for match in HEBREW_IN_CODE_PATTERN.finditer(text):
        segment = match.group()
        segment = segment[: _find_first_unpaired_bracket(segment)].rstrip(" ([{,+")
        parts.append((match.start(), match.start() + len(segment)))
    return parts


def _read_words(text: str) -> list[Span | None]:
    """The words in reading order. None marks a place where the Hebrew sentence interrupts."""
    tokens = list(TOKEN_PATTERN.finditer(text))
    pairs = _pair_brackets(tokens)
    words: list[Span | None] = []
    word_is_open = False
    index = 0
    while index < len(tokens):
        token = tokens[index]
        last = pairs.get(index, index)
        if token.lastgroup == "space":
            word_is_open = False
        elif token.lastgroup == "hebrew" or (token.lastgroup == "bracket" and index not in pairs):
            words.append(None)
            word_is_open = False
        elif word_is_open:
            words[-1] = (words[-1][0], tokens[last].end())
        else:
            words.append((token.start(), tokens[last].end()))
            word_is_open = True
        index = last + 1
    return words


def _pair_brackets(tokens: list[re.Match]) -> dict[int, int]:
    """Opening token number -> closing token number, only for brackets with no Hebrew inside."""
    pairs = {}
    open_brackets = []
    for index, token in enumerate(tokens):
        if token.lastgroup == "hebrew":
            open_brackets = [(opening, False) for opening, _ in open_brackets]
        elif token.lastgroup != "bracket":
            continue
        elif token.group() not in CLOSING_BRACKETS:
            open_brackets.append((index, True))
        elif open_brackets and tokens[open_brackets[-1][0]].group() == CLOSING_BRACKETS[token.group()]:
            opening, without_hebrew = open_brackets.pop()
            if without_hebrew:
                pairs[opening] = index
    return pairs


def _group_words(text: str, words: list[Span | None]) -> list[list[Span]]:
    phrases = []
    for index, word in enumerate(words):
        if word is None:
            continue
        if index and words[index - 1] is not None and _belong_together(text, words, index):
            phrases[-1].append(word)
        else:
            phrases.append([word])
    return phrases


def _belong_together(text: str, words: list[Span | None], index: int) -> bool:
    """Whether the word at this place continues the phrase of the word before it."""
    for position in (index - 1, index):
        if _is_sign(text, words[position]):
            return _has_english_on_both_sides(text, words, position)
    previous, word = words[index - 1], words[index]
    if _is_in_parentheses(text, previous) or _is_in_parentheses(text, word):
        return False
    return not _is_numbered_label(text, words, index - 1)


def _has_english_on_both_sides(text: str, words: list[Span | None], position: int) -> bool:
    for step in (-1, 1):
        neighbour = position
        while 0 <= neighbour < len(words) and words[neighbour] and _is_sign(text, words[neighbour]):
            neighbour += step
        if not (0 <= neighbour < len(words) and words[neighbour]):
            return False
        if step == -1 and _is_numbered_label(text, words, neighbour):
            return False
    return True


def _is_sign(text: str, word: Span) -> bool:
    return not _has_letter_or_digit(text[word[0] : word[1]])


def _is_numbered_label(text: str, words: list[Span | None], position: int) -> bool:
    written, *following = [text[word[0] : word[1]] if word else "" for word in words[position : position + 3]]
    if written.endswith(":"):
        return not _has_letter(written)
    # At the start of a Hebrew sentence too: "2 · LangGraph" must show its number on the right.
    starts_a_label = position == 0 or words[position - 1] is None
    if not starts_a_label or not re.fullmatch("[0-9]+,?", written):
        return False
    if not written.endswith(","):
        if not following or following.pop(0) not in LABEL_SEPARATORS:
            return False
    return bool(following) and _has_letter(following[0])


def _is_in_parentheses(text: str, word: Span) -> bool:
    """The whole word is one pair of parentheses, not for example "(a)(b)"."""
    start, end = word
    if text[start] != "(" or text[end - 1] != ")":
        return False
    return _find_first_unpaired_bracket(text[start + 1 : end - 1]) is None


def _find_first_unpaired_bracket(text: str) -> int | None:
    unpaired = []
    open_positions = []
    for position, character in enumerate(text):
        if character in CLOSING_BRACKETS.values():
            open_positions.append(position)
        elif character in CLOSING_BRACKETS:
            if open_positions and text[open_positions[-1]] == CLOSING_BRACKETS[character]:
                open_positions.pop()
            else:
                unpaired.append(position)
    return min(unpaired + open_positions, default=None)


def _has_letter_or_digit(text: str) -> bool:
    return bool(re.search("[A-Za-z0-9]", text))


def _has_letter(text: str) -> bool:
    return bool(re.search("[A-Za-z]", text))
