"""Design tokens.

Triton is drawn as an engraved instrument: one unbroken ink field, structure
cut into it with hairlines and type rather than stacked out of cards. Fills are
for hover and for the single live action; everything else is a rule, a weight,
or a space.

Champagne is reserved for the one thing the user should do next (the primary
button, the save action, progress). Emerald only ever means "ready"; terracotta
only ever means "failed". Everything else is ink and ivory.
"""

from app.core.job import STATUS_PENDING, STATUS_CONVERTING, STATUS_DONE, STATUS_ERROR

# surfaces, darkest to lightest
INK = "#08130F"            # window
INK_RAISED = "#0E1E17"     # list rows
INK_HOVER = "#142A21"      # secondary controls, hover
INK_LINE = "#1F3A2E"       # hairlines, scrollbar, progress track
RULE = "#1D3528"           # the cut between rows: visible, never a border
MARK = "#4C7A65"           # quiet marks that are still controls or still carry meaning

# champagne
CHAMPAGNE = "#E9D8A6"
CHAMPAGNE_HOVER = "#F4E7BE"
CHAMPAGNE_DIM = "#A99A6E"

# emerald
EMERALD = "#1F8F6B"        # logo field
EMERALD_SOFT = "#123A2C"   # tinted disc behind the empty-state icon
EMERALD_TEXT = "#56C29A"   # "ready" text and dots, readable on ink

# text
TEXT = "#F2EBDA"
TEXT_MUTED = "#93A99B"

# state
ERROR = "#E27D68"
WARNING = "#D9A441"

FONT_FAMILY = "Segoe UI"
FONT_STRONG = "Segoe UI Semibold"
FONT_BRAND = "Georgia"

# One family, a tight 1.15 ratio: a tool has many type roles and wide contrast
# between them reads as noise, not hierarchy.
SIZE_TITLE = 17   # the name of a screen
SIZE_BODY = 13    # a file name, a control that carries the action
SIZE_LABEL = 12   # ordinary controls and labels
SIZE_META = 11    # format, size, status

STATUS_COLORS = {
    STATUS_PENDING: TEXT_MUTED,
    STATUS_CONVERTING: CHAMPAGNE_DIM,
    STATUS_DONE: CHAMPAGNE,
    STATUS_ERROR: ERROR,
}
