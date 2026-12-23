from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User

from .models import Product


class SignupForm(UserCreationForm):
    first_name = forms.CharField(max_length=60, label="Full name",
                                 widget=forms.TextInput(attrs={'placeholder': 'Your name', 'autocomplete': 'name'}))
    email = forms.EmailField(label="Email address",
                             widget=forms.EmailInput(attrs={'placeholder': 'you@example.com', 'autocomplete': 'email'}))

    class Meta:
        model = User
        fields = ('first_name', 'username', 'email', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].help_text = "Letters, digits and @/./+/-/_ only."
        self.fields['username'].widget.attrs.update({'placeholder': 'Choose a username', 'autocomplete': 'username'})
        self.fields['password1'].label = "Password"
        self.fields['password1'].help_text = ""
        self.fields['password1'].widget.attrs.update({'placeholder': 'Create a password', 'autocomplete': 'new-password'})
        self.fields['password2'].label = "Confirm password"
        self.fields['password2'].help_text = ""
        self.fields['password2'].widget.attrs.update({'placeholder': 'Repeat password', 'autocomplete': 'new-password'})

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    username = forms.CharField(label="Username or email",
                               widget=forms.TextInput(attrs={'placeholder': 'Username or email', 'autofocus': True, 'autocomplete': 'username'}))
    password = forms.CharField(label="Password", strip=False,
                               widget=forms.PasswordInput(attrs={'placeholder': 'Your password', 'autocomplete': 'current-password'}))
    error_messages = {
        'invalid_login': "Incorrect username/email or password.",
        'inactive': "This account is inactive.",
    }


class CheckoutForm(forms.Form):
    full_name = forms.CharField(max_length=150, label="Full name")
    address = forms.CharField(max_length=500, label="Shipping address")
    city = forms.CharField(max_length=100, label="City")
    pincode = forms.RegexField(regex=r'^\d{6}$', label="Pincode",
                               error_messages={'invalid': "Enter a valid 6-digit pincode."})

    def clean(self):
        data = super().clean()
        for key in ('full_name', 'address', 'city'):
            if key in data:
                data[key] = data[key].strip()
                if not data[key]:
                    self.add_error(key, "This field is required.")
        return data


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ('name', 'category', 'description', 'price', 'mrp', 'stock', 'image_url', 'is_active')
        widgets = {'description': forms.Textarea(attrs={'rows': 4})}

    def clean_price(self):
        price = self.cleaned_data['price']
        if price <= 0:
            raise forms.ValidationError("Price must be more than 0.")
        return price

    def clean(self):
        data = super().clean()
        mrp, price = data.get('mrp'), data.get('price')
        if mrp is not None and price is not None and mrp < price:
            self.add_error('mrp', 'MRP cannot be lower than the selling price.')
        return data
