from django.contrib.auth.models import AbstractUser
from django.db import models

from users.managers import CustomUserManager


class User(AbstractUser):
    objects = CustomUserManager()
    username = None  # Убираем стандартный username
    email = models.EmailField(unique=True, verbose_name='Email')

    avatar = models.ImageField(upload_to='users/avatars/', blank=True, null=True, verbose_name='Аватар')
    phone = models.CharField(max_length=35, blank=True, null=True, verbose_name='Телефон')
    country = models.CharField(max_length=100, blank=True, null=True, verbose_name='Страна')
    token = models.CharField(max_length=100, blank=True, null=True, verbose_name='Токен верификации')

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'
        permissions = [
            ('can_view_all_users', 'Может просматривать список всех пользователей'),
            ('can_block_user', 'Может блокировать пользователей'),
        ]

    def __str__(self):
        return self.email
