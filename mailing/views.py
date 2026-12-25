from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import TemplateView, ListView, DetailView, CreateView, UpdateView, DeleteView

from mailing.forms import ClientForm, MessageForm, MailingForm
from mailing.mixins import OwnerRequiredMixin
from mailing.models import Client, Message, Mailing, MailingAttempt
from mailing.services import send_mailing, get_home_stats_from_cache


# --- ГЛАВНАЯ СТРАНИЦА ---
class HomeView(TemplateView):
    template_name = 'mailing/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Общая статистика из кеша
        context.update(get_home_stats_from_cache())

        # Персональная статистика пользователя
        if self.request.user.is_authenticated:
            user_attempts = MailingAttempt.objects.filter(mailing__owner=self.request.user)
            success_attempts = user_attempts.filter(status=MailingAttempt.SUCCESS)
            context['user_success_attempts'] = success_attempts.count()
            context['user_failed_attempts'] = user_attempts.filter(status=MailingAttempt.FAILED).count()
            # Считаем общее количество отправленных писем по успешным попыткам
            total_sent = sum(attempt.mailing.recipients.count() for attempt in success_attempts)
            context['user_sent_messages'] = total_sent

        return context


# --- УПРАВЛЕНИЕ КЛИЕНТАМИ (Client) ---
class ClientListView(LoginRequiredMixin, ListView):
    model = Client
    template_name = 'mailing/client_list.html'

    def get_queryset(self):
        user = self.request.user
        # Менеджер может просматривать всех клиентов
        if user.has_perm('mailing.can_view_all_mailings') or user.is_superuser:
            return Client.objects.all()
        return Client.objects.filter(owner=user)


class ClientDetailView(LoginRequiredMixin, DetailView):
    model = Client
    template_name = 'mailing/client_detail.html'

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        user = self.request.user
        if obj.owner != user and not (user.has_perm('mailing.can_view_all_mailings') or user.is_superuser):
            raise PermissionDenied
        return obj


class ClientCreateView(LoginRequiredMixin, CreateView):
    model = Client
    form_class = ClientForm
    template_name = 'mailing/client_form.html'
    success_url = reverse_lazy('mailing:client_list')

    def form_valid(self, form):
        if self.request.user.is_authenticated:
            form.instance.owner = self.request.user
        return super().form_valid(form)


class ClientUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    model = Client
    form_class = ClientForm
    template_name = 'mailing/client_form.html'
    success_url = reverse_lazy('mailing:client_list')


class ClientDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    model = Client
    template_name = 'mailing/client_confirm_delete.html'
    success_url = reverse_lazy('mailing:client_list')


# --- УПРАВЛЕНИЕ СООБЩЕНИЯМИ (Message) ---
class MessageListView(LoginRequiredMixin, ListView):
    model = Message
    template_name = 'mailing/message_list.html'

    def get_queryset(self):
        return Message.objects.filter(owner=self.request.user)


class MessageDetailView(LoginRequiredMixin, OwnerRequiredMixin, DetailView):
    model = Message
    template_name = 'mailing/message_detail.html'


class MessageCreateView(LoginRequiredMixin, CreateView):
    model = Message
    form_class = MessageForm
    template_name = 'mailing/message_form.html'
    success_url = reverse_lazy('mailing:message_list')

    def form_valid(self, form):
        if self.request.user.is_authenticated:
            form.instance.owner = self.request.user
        return super().form_valid(form)


class MessageUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    model = Message
    form_class = MessageForm
    template_name = 'mailing/message_form.html'
    success_url = reverse_lazy('mailing:message_list')


class MessageDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    model = Message
    template_name = 'mailing/message_confirm_delete.html'
    success_url = reverse_lazy('mailing:message_list')


# --- УПРАВЛЕНИЕ РАССЫЛКАМИ (Mailing) ---
class MailingListView(LoginRequiredMixin, ListView):
    model = Mailing
    template_name = 'mailing/mailing_list.html'

    def get_queryset(self):
        user = self.request.user
        if user.has_perm('mailing.can_view_all_mailings') or user.is_superuser:
            return Mailing.objects.all()
        return Mailing.objects.filter(owner=user)


class MailingDetailView(LoginRequiredMixin, DetailView):
    model = Mailing
    template_name = 'mailing/mailing_detail.html'

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        user = self.request.user
        if obj.owner != user and not (user.has_perm('mailing.can_view_all_mailings') or user.is_superuser):
            raise PermissionDenied
        return obj


class MailingCreateView(LoginRequiredMixin, CreateView):
    model = Mailing
    form_class = MailingForm
    template_name = 'mailing/mailing_form.html'
    success_url = reverse_lazy('mailing:mailing_list')

    def get_form(self, form_class=None):
        # В выпадающих списках показываем только своих клиентов и сообщения
        form = super().get_form(form_class)
        form.fields['message'].queryset = Message.objects.filter(owner=self.request.user)
        form.fields['recipients'].queryset = Client.objects.filter(owner=self.request.user)
        return form

    def form_valid(self, form):
        if self.request.user.is_authenticated:
            form.instance.owner = self.request.user
        return super().form_valid(form)


class MailingUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    model = Mailing
    form_class = MailingForm
    template_name = 'mailing/mailing_form.html'
    success_url = reverse_lazy('mailing:mailing_list')


class MailingDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    model = Mailing
    template_name = 'mailing/mailing_confirm_delete.html'
    success_url = reverse_lazy('mailing:mailing_list')


# --- ОТПРАВКА ПО ТРЕБОВАНИЮ И ПОПЫТКИ ---
class SendMailingNowView(LoginRequiredMixin, View):
    def post(self, request, pk):
        mailing = get_object_or_404(Mailing, pk=pk)
        if mailing.owner != request.user:
            raise PermissionDenied
        send_mailing(mailing)
        messages.success(request, f'Запущена обработка рассылки #{mailing.id}.')
        return redirect('mailing:mailing_detail', pk=pk)


class DisableMailingView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Отключение рассылки менеджером."""
    permission_required = 'mailing.can_disable_mailing'

    def post(self, request, pk):
        mailing = get_object_or_404(Mailing, pk=pk)
        mailing.status = Mailing.COMPLETED
        mailing.save(update_fields=['status'])
        messages.warning(request, f'Рассылка #{mailing.id} отключена менеджером.')
        return redirect('mailing:mailing_detail', pk=pk)


class MailingAttemptListView(LoginRequiredMixin, ListView):
    model = MailingAttempt
    template_name = 'mailing/attempt_list.html'
    ordering = ['-attempt_time']

    def get_queryset(self):
        user = self.request.user
        if user.has_perm('mailing.can_view_all_mailings') or user.is_superuser:
            return MailingAttempt.objects.all().order_by('-attempt_time')
        return MailingAttempt.objects.filter(mailing__owner=user).order_by('-attempt_time')
