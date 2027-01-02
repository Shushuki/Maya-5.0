"""The page "Mobile Companion" in Maya's window. All of it is in python/companion.py. She has no tool for it: only Robin's clicks open the line or let a phone in."""
try:
    import companion
    import sections
    sections.register('companion',companion.page,companion.act)
    companion.changed = sections.refresh
except (ImportError,ValueError,AttributeError):
    pass                     # an older Maya without this page. She starts as always
