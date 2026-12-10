from django import forms
from .models import Inquiry


class InquiryForm(forms.ModelForm):
    class Meta:
        model = Inquiry
        fields = ("name", "email", "message")
        widgets = {
            "name": forms.TextInput(attrs={"class": "luxe-input", "placeholder": "Your name"}),
            "email": forms.EmailInput(attrs={"class": "luxe-input", "placeholder": "Your email"}),
            "message": forms.Textarea(attrs={"class": "luxe-input", "rows": 4, "placeholder": "Your message about the artwork..."}),
        }
