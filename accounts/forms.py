from django.contrib.auth.forms import AuthenticationForm

from .form_mixins import TailwindFormMixin


class StyledAuthenticationForm(TailwindFormMixin, AuthenticationForm):
    '''Login form with Tailwind-styled widgets.'''

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style_fields()
