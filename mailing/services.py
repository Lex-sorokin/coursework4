import smtplib
from django.core.mail import send_mail
from django.utils import timezone
from config import settings
from mailing.models import Mailing, MailingAttempt
from django.core.cache import cache
from mailing.models import Client


def send_mailing(mailing: Mailing):
    """Функция отправки одной конкретной рассылки."""
    now = timezone.now()

    # 1. Если время окончания рассылки уже прошло — завершаем её
    if now > mailing.end_time:
        if mailing.status != Mailing.COMPLETED:
            mailing.status = Mailing.COMPLETED
            mailing.save(update_fields=['status'])
        return

    # 2. Если время начала еще не наступило — ничего не делаем
    if now < mailing.start_time:
        return

    # 3. Если рассылка была в статусе 'Создана', переводим в 'Запущена'
    if mailing.status == Mailing.CREATED:
        mailing.status = Mailing.STARTED
        mailing.save(update_fields=['status'])

    # Получаем список email всех получателей
    recipient_emails = list(mailing.recipients.values_list('email', flat=True))
    if not recipient_emails:
        return

    # 4. Отправляем письма и фиксируем попытку
    try:
        send_mail(
            subject=mailing.message.subject,
            message=mailing.message.body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipient_emails,
            fail_silently=False,
        )
        MailingAttempt.objects.create(
            status=MailingAttempt.SUCCESS,
            server_response='250 OK: Сообщения успешно отправлены',
            mailing=mailing
        )
    except smtplib.SMTPException as e:
        MailingAttempt.objects.create(
            status=MailingAttempt.FAILED,
            server_response=f'SMTP ошибка: {str(e)}',
            mailing=mailing
        )
    except Exception as e:
        MailingAttempt.objects.create(
            status=MailingAttempt.FAILED,
            server_response=f'Ошибка отправки: {str(e)}',
            mailing=mailing
        )


def send_all_active_mailings():
    """Функция для запуска всех актуальных рассылок (для командной строки)."""
    now = timezone.now()
    # Находим рассылки, которые еще не завершены, и время старта уже наступило
    mailings = Mailing.objects.filter(
        status__in=[Mailing.CREATED, Mailing.STARTED],
        start_time__lte=now
    )
    for mailing in mailings:
        send_mailing(mailing)

def get_home_stats_from_cache():
    """Серверное кеширование общих показателей для главной страницы."""
    stats = cache.get('home_stats')
    if stats is None:
        stats = {
            'total_mailings': Mailing.objects.count(),
            'active_mailings': Mailing.objects.filter(status=Mailing.STARTED).count(),
            'unique_clients': Client.objects.values('email').distinct().count(),
        }
        cache.set('home_stats', stats, 60 * 5)  # Кешируем на 5 минут
    return stats