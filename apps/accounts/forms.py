from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm, PasswordChangeForm
from .models import User


class SignUpForm(UserCreationForm):
    email = forms.EmailField(
        max_length=255,
        widget=forms.EmailInput(attrs={"class": "luxe-input", "placeholder": "Email address"}),
    )
    full_name = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={"class": "luxe-input", "placeholder": "Full name"}),
    )
    password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "luxe-input", "placeholder": "Password"}),
    )
    password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "luxe-input", "placeholder": "Confirm password"}),
    )

    class Meta:
        model = User
        fields = ("email", "full_name", "password1", "password2")


class LoginForm(AuthenticationForm):
    username = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": "luxe-input", "placeholder": "Email address"}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "luxe-input", "placeholder": "Password"}),
    )


class CustomPasswordChangeForm(PasswordChangeForm):
    old_password = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "luxe-input", "placeholder": "Current password"}),
    )
    new_password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "luxe-input", "placeholder": "New password"}),
    )
    new_password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "luxe-input", "placeholder": "Confirm new password"}),
    )
