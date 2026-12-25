import secrets
from django.contrib import messages
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy, reverse
from django.views.generic import CreateView
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.views import View
from django.views.generic import ListView


from config import settings
from users.forms import UserRegisterForm
from users.models import User



class RegisterView(CreateView):
    model = User
    form_class = UserRegisterForm
    template_name = 'users/register.html'
    success_url = reverse_lazy('users:login')

    def form_valid(self, form):
        user = form.save(commit=False)
        user.is_active = False  # Блокируем вход до подтверждения email
        token = secrets.token_hex(16)
        user.token = token
        user.save()

        # Формируем ссылку для подтверждения
        host = self.request.get_host()
        url = f'http://{host}{reverse("users:email_verify", args=[token])}'

        send_mail(
            subject='Подтверждение регистрации в сервисе рассылок',
            message=f'Для активации аккаунта перейдите по ссылке: {url}',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
        )
        messages.info(self.request, 'На вашу почту отправлено письмо со ссылкой для подтверждения регистрации.')
        return super().form_valid(form)


def email_verification(request, token):
    """Активация пользователя при переходе по ссылке из письма."""
    user = get_object_or_404(User, token=token)
    user.is_active = True
    user.token = None  # Очищаем использованный токен
    user.save()
    messages.success(request, 'Email успешно подтвержден! Теперь вы можете войти в систему.')
    return redirect(reverse('users:login'))


class UserListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    model = User
    template_name = 'users/user_list.html'
    permission_required = 'users.can_view_all_users'

class ToggleUserBlockView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = 'users.can_block_user'

    def post(self, request, pk):
        user_to_block = get_object_or_404(User, pk=pk)
        if not user_to_block.is_superuser:
            user_to_block.is_active = not user_to_block.is_active
            user_to_block.save(update_fields=['is_active'])
            status_text = 'разблокирован' if user_to_block.is_active else 'заблокирован'
            messages.info(request, f'Пользователь {user_to_block.email} {status_text}.')
        return redirect('users:user_list')
