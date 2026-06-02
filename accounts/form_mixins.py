'''Shared form helpers, kept here so every app's forms look consistent.'''

from django import forms

INPUT_CLASSES = (
    'mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 '
    'text-sm text-slate-800 placeholder-slate-400 shadow-sm transition-all '
    'focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-500/20'
)
SELECT_CLASSES = (
    'mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 '
    'text-sm text-slate-800 shadow-sm transition-all '
    'focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-500/20'
)
CHECKBOX_CLASSES = (
    'h-4 w-4 rounded border-slate-300 text-brand-600 '
    'focus:ring-2 focus:ring-brand-500/20 focus:ring-offset-0'
)


class TailwindFormMixin:
    '''Apply Tailwind utility classes to every widget on the form.

    Call :meth:`style_fields` at the end of ``__init__``.
    '''

    def style_fields(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault('class', CHECKBOX_CLASSES)
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs.setdefault('class', SELECT_CLASSES)
            elif isinstance(widget, forms.Textarea):
                widget.attrs.setdefault('class', INPUT_CLASSES)
                widget.attrs.setdefault('rows', 3)
            else:
                widget.attrs.setdefault('class', INPUT_CLASSES)
