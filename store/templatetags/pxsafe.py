"""{{ data|js }} – put server JSON inside a <script> safely: '<', '>' and '&' are escaped, so text such as
'</script>' inside the data can never end the script and run as HTML. Loaded for every template
(settings TEMPLATES 'builtins')."""
import json

from django import template
from django.utils.safestring import mark_safe

register = template.Library()
_ESC = {ord('<'): '\\u003C', ord('>'): '\\u003E', ord('&'): '\\u0026', 0x2028: '\\u2028', 0x2029: '\\u2029'}


@register.filter(name='js')
def js(value, default='null'):
    if value is None or value == '':
        return mark_safe(default)
    if isinstance(value, str):
        try:
            json.loads(value)                         # already JSON text from the view
            text = value
        except ValueError:
            text = json.dumps(value)
    else:
        text = json.dumps(value, default=str)
    return mark_safe(text.translate(_ESC))
