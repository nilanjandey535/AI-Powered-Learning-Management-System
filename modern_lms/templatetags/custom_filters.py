from django import template

register = template.Library()

@register.filter
def seconds_to_hours(seconds):

    return round(seconds / 3600, 1)

@register.filter
def seconds_to_minutes(seconds):

    return round(seconds / 60)

@register.filter
def format_duration(seconds):

    if seconds >= 3600:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        if minutes > 0:
            return f"{hours}h {minutes}m"
        return f"{hours}h"
    else:
        minutes = int(seconds // 60)
        return f"{minutes}m"

@register.filter
def replace(value, arg):

    if not value:
        return ""
    parts = arg.split(':')
    if len(parts) != 2:
        return value
    return value.replace(parts[0], parts[1])
