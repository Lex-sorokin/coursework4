from django.contrib.auth.forms import UserCreationForm, AuthenticationForm, PasswordResetForm, SetPasswordForm
from mailing.forms import StyleFormMixin
from users.models import User


class UserRegisterForm(StyleFormMixin, UserCreationForm):
    class Meta:
        model = User
        fields = ('email', 'phone', 'country', 'avatar', 'password1', 'password2')


class UserLoginForm(StyleFormMixin, AuthenticationForm):
    pass


class UserPasswordResetForm(StyleFormMixin, PasswordResetForm):
    pass


class UserSetPasswordForm(StyleFormMixin, SetPasswordForm):
    pass
