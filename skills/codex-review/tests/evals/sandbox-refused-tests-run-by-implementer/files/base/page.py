from durations import format_duration


def render(seconds):
    return f'<p>Time left: <span class="badge">{format_duration(seconds)}</span></p>'
