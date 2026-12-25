from django.core.management.base import BaseCommand
from mailing.services import send_all_active_mailings


class Command(BaseCommand):
    help = 'Запускает отправку всех активных рассылок'

    def handle(self, *args, **options):
        self.stdout.write('Начинаем проверку и отправку рассылок...')
        send_all_active_mailings()
        self.stdout.write(self.style.SUCCESS('Обработка рассылок успешно завершена!'))

