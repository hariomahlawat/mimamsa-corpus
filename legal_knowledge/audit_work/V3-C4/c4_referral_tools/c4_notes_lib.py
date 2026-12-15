"""India Code editorial NOTES detection (decision 2026-12-09). Used to exclude NOTES text from the verified public set."""
import re

NOTES_HEAD = re.compile(r"^\s*NOTES?\s*\.?\s*$")
NUM = re.compile(r"^\s*(\d{1,3})([A-Z]{0,2})\s*\.(\s|$)")
CAPS = re.compile(r"^\s*[A-Z][A-Z ,.\-()&']{3,}$")


def notes_line_mask(lines):
    """True for lines inside an India Code NOTES block (heading included). A block runs from a NOTES heading until a
    numbered line that is not the next note number, an all-caps heading, or another NOTES heading."""
    mask = [False] * len(lines)
    i = 0
    while i < len(lines):
        if NOTES_HEAD.match(lines[i]):
            mask[i] = True
            k, j = 1, i + 1
            while j < len(lines):
                s = lines[j]
                if NOTES_HEAD.match(s):
                    break
                m = NUM.match(s)
                if m:
                    if int(m.group(1)) == k and not m.group(2):
                        k += 1
                    else:
                        break
                elif CAPS.match(s) and len(s.strip()) > 4:
                    break
                mask[j] = True
                j += 1
            i = j
        else:
            i += 1
    return mask


def strip_notes(text):
    lines = text.split("\n")
    m = notes_line_mask(lines)
    return "\n".join(l for l, x in zip(lines, m) if not x), sum(m)


def notes_only(text):
    lines = text.split("\n")
    m = notes_line_mask(lines)
    return "\n".join(l for l, x in zip(lines, m) if x)
