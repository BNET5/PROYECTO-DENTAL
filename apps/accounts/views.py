from rest_framework import generics, permissions
from .models import CustomUser
from .serializers import UserSerializer
from allauth.account.views import LoginView
from django_ratelimit.decorators import ratelimit
from django.utils.decorators import method_decorator
from django.views.generic import TemplateView, ListView, CreateView, UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django import forms

class ProfileView(generics.RetrieveUpdateAPIView):
    queryset = CustomUser.objects.all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

@method_decorator(ratelimit(key='ip', rate='5/m', method='POST', block=True), name='post')
class RatelimitedLoginView(LoginView):
    pass

class ProfileEditForm(forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = ['first_name', 'last_name', 'email', 'telefono']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
        }

class UserProfileView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = CustomUser
    form_class = ProfileEditForm
    template_name = 'account/profile.html'
    success_url = reverse_lazy('user_profile')
    success_message = "Perfil actualizado con éxito."

    def get_object(self):
        return self.request.user

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.role == CustomUser.Role.ADMIN or self.request.user.is_superuser:
            context['users_list'] = CustomUser.objects.all().exclude(id=self.request.user.id)
        return context

class UserForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}), required=False)
    
    class Meta:
        model = CustomUser
        fields = ['username', 'email', 'first_name', 'last_name', 'role', 'telefono', 'is_active']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        password = self.cleaned_data.get("password")
        if password:
            user.set_password(password)
        if commit:
            user.save()
        return user

class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and (self.request.user.role == CustomUser.Role.ADMIN or self.request.user.is_superuser)

class UserCreateView(AdminRequiredMixin, SuccessMessageMixin, CreateView):
    model = CustomUser
    form_class = UserForm
    template_name = 'account/user_form.html'
    success_url = reverse_lazy('user_profile')
    success_message = "Usuario creado con éxito."

class UserUpdateView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    model = CustomUser
    form_class = UserForm
    template_name = 'account/user_form.html'
    success_url = reverse_lazy('user_profile')
    success_message = "Usuario actualizado con éxito."
