"""When a tool fails, one sentence: what did not work, and what Robin can do. Switch OFF to leave the old text."""
ON = True

HELP = dict(
    weather='You can ask again in a minute, or name another town.',
    calendar='You can open the calendar yourself, or ask again later.',
    mail='You can open the mail yourself, or ask again later.',
    reminder='You can say the reminder again, with a time.',
    search='You can ask again, or name the subject in other words.',
    tool='You can try again, or ask for something else.',
)


def enabled():
    return bool(ON)


def say(what, problem=''):
    """One sentence. what: weather, calendar, mail, reminder, search, or a tool name."""
    if not enabled():
        return str(problem or 'That did not work.')
    key = str(what or 'tool').lower()
    help_ = HELP.get(key, HELP['tool'])
    name = {'weather': 'The weather', 'calendar': 'The calendar', 'mail': 'The mail',
            'reminder': 'The reminder', 'search': 'The search'}.get(key, 'That')
    return f'{name} did not work. {help_}'
