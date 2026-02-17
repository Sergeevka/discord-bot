import discord
from discord import app_commands
from discord.ext import commands, tasks
from datetime import datetime, timedelta
from typing import Optional
from database import db


class BanCommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.check_expired_bans.start()

    @tasks.loop(minutes=5)
    async def check_expired_bans(self):
        """Проверка истекших банов"""
        try:
            expired_bans = db.get_expired_bans()

            for ban in expired_bans:
                if ban['is_active'] == 1:
                    # Пытаемся разбанить пользователя
                    guild = self.bot.get_guild(ban['guild_id'])
                    if guild:
                        try:
                            await guild.unban(discord.Object(id=ban['user_id']),
                                              reason="Срок бана истек")
                            print(f"✅ Автоматически разбанен пользователь {ban['username']} (ID: {ban['user_id']})")
                        except discord.NotFound:
                            print(f"⚠️ Пользователь {ban['username']} не найден для разбана")
                        except discord.Forbidden:
                            print(f"❌ Нет прав для разбана пользователя {ban['username']}")
                        except Exception as e:
                            print(f"❌ Ошибка при авторазбане: {e}")

                    # Помечаем бан как неактивный
                    db.deactivate_ban(ban['id'])

        except Exception as e:
            print(f"❌ Ошибка в check_expired_bans: {e}")

    @check_expired_bans.before_loop
    async def before_check_expired_bans(self):
        await self.bot.wait_until_ready()

    # ========== КОМАНДА BAN ==========
    @app_commands.command(name="ban", description="Забанить пользователя")
    @app_commands.describe(
        user="Пользователь для бана",
        days="Дней бана (1-30, -1 для перманентного)",
        reason="Причина бана"
    )
    @app_commands.checks.has_permissions(ban_members=True)
    async def ban_command(self, interaction: discord.Interaction,
                          user: discord.Member,
                          days: int = 7,
                          reason: str = "Причина не указана"):
        """
        Команда для бана пользователя
        days: 1-30 дней, -1 для перманентного бана
        """

        # Проверяем корректность дней
        if days != -1 and (days < 1 or days > 30):
            await interaction.response.send_message(
                "❌ Количество дней должно быть от 1 до 30 или -1 для перманентного бана!",
                ephemeral=True
            )
            return

        # Проверяем, нельзя ли забанить себя
        if user.id == interaction.user.id:
            await interaction.response.send_message(
                "❌ Вы не можете забанить самого себя!",
                ephemeral=True
            )
            return

        # Проверяем, нельзя ли забанить бота
        if user.bot:
            await interaction.response.send_message(
                "❌ Вы не можете забанить бота!",
                ephemeral=True
            )
            return

        # Проверяем иерархию ролей
        if interaction.user.top_role.position <= user.top_role.position:
            await interaction.response.send_message(
                "❌ Вы не можете забанить пользователя с равной или более высокой ролью!",
                ephemeral=True
            )
            return

        # Создаем embed для уведомления
        if days == -1:
            duration_text = "🔴 **ПЕРМАНЕНТНЫЙ БАН**"
            expire_text = "Никогда"
            color = discord.Color.red()
        else:
            duration_text = f"🟡 **{days} дней**"
            expire_time = datetime.now() + timedelta(days=days)
            expire_text = f"<t:{int(expire_time.timestamp())}:F> (<t:{int(expire_time.timestamp())}:R>)"
            color = discord.Color.orange()

        # Основной embed для бана
        ban_embed = discord.Embed(
            title="🔨 ПОЛЬЗОВАТЕЛЬ ЗАБАНЕН",
            description=f"**{user.mention}** был забанен на сервере.",
            color=color,
            timestamp=datetime.now()
        )

        ban_embed.set_thumbnail(url=user.display_avatar.url)

        ban_embed.add_field(
            name="👤 Пользователь",
            value=f"{user.mention}\n`{user.name}`\nID: `{user.id}`",
            inline=True
        )

        ban_embed.add_field(
            name="👮 Модератор",
            value=f"{interaction.user.mention}\n`{interaction.user.name}`",
            inline=True
        )

        ban_embed.add_field(
            name="⏱️ Длительность",
            value=duration_text,
            inline=True
        )

        ban_embed.add_field(
            name="📝 Причина",
            value=f"```{reason[:1000]}```",
            inline=False
        )

        if days != -1:
            ban_embed.add_field(
                name="🗓️ Истекает",
                value=expire_text,
                inline=True
            )

        ban_embed.set_footer(text=f"ID бана будет сгенерирован после выполнения")

        # Отправляем embed перед выполнением бана
        await interaction.response.send_message(embed=ban_embed)

        try:
            # Выполняем бан
            if days == -1:
                # Перманентный бан
                await user.ban(reason=f"{reason} | Модератор: {interaction.user}")
                duration_days = None
            else:
                # Временный бан
                await user.ban(reason=f"{reason} | Модератор: {interaction.user} | Длительность: {days} дней",
                               delete_message_days=1)
                duration_days = days

            # Сохраняем в базу данных
            ban_id = db.add_ban(
                user_id=user.id,
                username=str(user),
                moderator_id=interaction.user.id,
                moderator_name=str(interaction.user),
                reason=reason,
                duration_days=duration_days,
                guild_id=interaction.guild.id
            )

            # Обновляем embed с ID бана
            ban_embed.set_footer(text=f"ID бана: {ban_id if ban_id else 'Не сохранено в БД'}")
            ban_embed.add_field(
                name="✅ Статус",
                value="Пользователь успешно забанен",
                inline=True
            )

            # Редактируем сообщение
            message = await interaction.original_response()
            await message.edit(embed=ban_embed)

            # Отправляем уведомление в ЛС пользователю
            try:
                user_embed = discord.Embed(
                    title="🔨 ВЫ БЫЛИ ЗАБАНЕНЫ",
                    description=f"Вы были забанены на сервере **{interaction.guild.name}**.",
                    color=discord.Color.red(),
                    timestamp=datetime.now()
                )

                user_embed.add_field(name="👮 Модератор", value=str(interaction.user), inline=True)
                user_embed.add_field(name="⏱️ Длительность", value=duration_text, inline=True)
                user_embed.add_field(name="📝 Причина", value=reason, inline=False)

                if days != -1:
                    user_embed.add_field(
                        name="🗓️ Бан истекает",
                        value=expire_text,
                        inline=False
                    )

                user_embed.add_field(
                    name="📋 ID бана",
                    value=f"`{ban_id if ban_id else 'Неизвестно'}`",
                    inline=True
                )

                user_embed.set_footer(text="По вопросам обращайтесь к администрации сервера")

                await user.send(embed=user_embed)

            except discord.Forbidden:
                print(f"Не удалось отправить DM забаненному пользователю {user.name}")
            except Exception as e:
                print(f"Ошибка при отправке DM: {e}")

            # Отправляем в лог-канал
            log_channel_id = 123456789012345679  # ЗАМЕНИТЕ НА ВАШ ID КАНАЛА ДЛЯ ЛОГОВ
            log_channel = self.bot.get_channel(log_channel_id)

            if log_channel:
                log_embed = discord.Embed(
                    title="📋 ЛОГ: Выдан бан",
                    color=discord.Color.dark_red(),
                    timestamp=datetime.now()
                )

                log_embed.add_field(name="👤 Пользователь", value=f"{user.mention} ({user.name})", inline=True)
                log_embed.add_field(name="👮 Модератор", value=interaction.user.mention, inline=True)
                log_embed.add_field(name="⏱️ Длительность", value=duration_text, inline=True)
                log_embed.add_field(name="📝 Причина", value=reason, inline=False)
                log_embed.add_field(name="📋 ID бана", value=f"`{ban_id}`", inline=True)

                await log_channel.send(embed=log_embed)

        except discord.Forbidden:
            error_embed = discord.Embed(
                title="❌ ОШИБКА",
                description="У бота недостаточно прав для бана этого пользователя!",
                color=discord.Color.red()
            )

            message = await interaction.original_response()
            await message.edit(embed=error_embed)

        except Exception as e:
            error_embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка при бане пользователя: ```{str(e)[:500]}```",
                color=discord.Color.red()
            )

            message = await interaction.original_response()
            await message.edit(embed=error_embed)

    # ========== КОМАНДА UNBAN ==========
    @app_commands.command(name="unban", description="Разбанить пользователя")
    @app_commands.describe(
        user_id="ID пользователя для разбана",
        reason="Причина разбана"
    )
    @app_commands.checks.has_permissions(ban_members=True)
    async def unban_command(self, interaction: discord.Interaction,
                            user_id: str,
                            reason: str = "Причина не указана"):
        """
        Команда для разбана пользователя по ID
        """

        # Пытаемся преобразовать ID
        try:
            user_id_int = int(user_id)
        except ValueError:
            await interaction.response.send_message(
                "❌ Неверный формат ID! ID должен быть числом.",
                ephemeral=True
            )
            return

        # Создаем embed для уведомления
        unban_embed = discord.Embed(
            title="🔓 ПОПЫТКА РАЗБАНА",
            description=f"Попытка разбанить пользователя с ID `{user_id_int}`",
            color=discord.Color.blue(),
            timestamp=datetime.now()
        )

        unban_embed.add_field(
            name="👮 Модератор",
            value=f"{interaction.user.mention}\n`{interaction.user.name}`",
            inline=True
        )

        unban_embed.add_field(
            name="📝 Причина",
            value=f"```{reason[:1000]}```",
            inline=False
        )

        await interaction.response.send_message(embed=unban_embed)

        try:
            # Пытаемся получить пользователя из банов Discord
            user = discord.Object(id=user_id_int)

            # Сначала проверяем, есть ли активный бан в БД
            active_ban = db.get_ban_by_user_id(user_id_int, interaction.guild.id)

            # Выполняем разбан
            await interaction.guild.unban(user, reason=f"{reason} | Модератор: {interaction.user}")

            # Если был активный бан в БД, деактивируем его
            if active_ban:
                db.deactivate_ban(active_ban['id'], interaction.user.id, str(interaction.user), reason)

            # Обновляем embed
            unban_embed.title = "✅ ПОЛЬЗОВАТЕЛЬ РАЗБАНЕН"
            unban_embed.color = discord.Color.green()
            unban_embed.description = f"Пользователь с ID `{user_id_int}` успешно разбанен!"

            unban_embed.add_field(
                name="✅ Статус",
                value="Пользователь успешно разбанен",
                inline=True
            )

            if active_ban:
                unban_embed.add_field(
                    name="📋 ID бана",
                    value=f"`{active_ban['id']}`",
                    inline=True
                )

            # Редактируем сообщение
            message = await interaction.original_response()
            await message.edit(embed=unban_embed)

            # Пытаемся отправить уведомление пользователю
            try:
                user_obj = await self.bot.fetch_user(user_id_int)

                user_dm_embed = discord.Embed(
                    title="✅ ВЫ РАЗБАНЕНЫ",
                    description=f"Вы были разбанены на сервере **{interaction.guild.name}**.",
                    color=discord.Color.green(),
                    timestamp=datetime.now()
                )

                user_dm_embed.add_field(name="👮 Модератор", value=str(interaction.user), inline=True)
                user_dm_embed.add_field(name="📝 Причина", value=reason, inline=False)
                user_dm_embed.add_field(
                    name="🔗 Приглашение",
                    value=f"[Присоединиться к серверу](https://discord.gg/PhbPbKcFhw)",  # ЗАМЕНИТЕ НА ВАШУ ССЫЛКУ
                    inline=False
                )

                await user_obj.send(embed=user_dm_embed)

            except discord.NotFound:
                print(f"Пользователь с ID {user_id_int} не найден для отправки DM")
            except discord.Forbidden:
                print(f"Не удалось отправить DM пользователю с ID {user_id_int}")
            except Exception as e:
                print(f"Ошибка при отправке DM: {e}")

            # Отправляем в лог-канал
            log_channel_id = 123456789012345679  # ЗАМЕНИТЕ НА ВАШ ID КАНАЛА ДЛЯ ЛОГОВ
            log_channel = self.bot.get_channel(log_channel_id)

            if log_channel:
                log_embed = discord.Embed(
                    title="📋 ЛОГ: Выдан разбан",
                    color=discord.Color.dark_green(),
                    timestamp=datetime.now()
                )

                username = f"User_{user_id_int}"
                try:
                    user_obj = await self.bot.fetch_user(user_id_int)
                    username = str(user_obj)
                except:
                    pass

                log_embed.add_field(name="👤 Пользователь", value=f"ID: `{user_id_int}`\nИмя: {username}", inline=True)
                log_embed.add_field(name="👮 Модератор", value=interaction.user.mention, inline=True)
                log_embed.add_field(name="📝 Причина", value=reason, inline=False)

                if active_ban:
                    log_embed.add_field(name="📋 ID бана", value=f"`{active_ban['id']}`", inline=True)

                await log_channel.send(embed=log_embed)

        except discord.NotFound:
            # Пользователь не найден в банах
            error_embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Пользователь с ID `{user_id_int}` не найден в списке банов!",
                color=discord.Color.red()
            )

            message = await interaction.original_response()
            await message.edit(embed=error_embed)

        except discord.Forbidden:
            error_embed = discord.Embed(
                title="❌ ОШИБКА",
                description="У бота недостаточно прав для разбана!",
                color=discord.Color.red()
            )

            message = await interaction.original_response()
            await message.edit(embed=error_embed)

        except Exception as e:
            error_embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка при разбане: ```{str(e)[:500]}```",
                color=discord.Color.red()
            )

            message = await interaction.original_response()
            await message.edit(embed=error_embed)

    # ========== ОБРАБОТЧИКИ ОШИБОК ==========
    @ban_command.error
    async def ban_command_error(self, interaction: discord.Interaction, error):
        if isinstance(error, app_commands.MissingPermissions):
            await interaction.response.send_message(
                "❌ У вас нет прав для бана пользователей!",
                ephemeral=True
            )
        else:
            await interaction.response.send_message(
                f"❌ Произошла ошибка: {str(error)}",
                ephemeral=True
            )
            print(f"Ошибка в команде ban: {error}")

    @unban_command.error
    async def unban_command_error(self, interaction: discord.Interaction, error):
        if isinstance(error, app_commands.MissingPermissions):
            await interaction.response.send_message(
                "❌ У вас нет прав для разбана пользователей!",
                ephemeral=True
            )
        else:
            await interaction.response.send_message(
                f"❌ Происхошла ошибка: {str(error)}",
                ephemeral=True
            )
            print(f"Ошибка в команде unban: {error}")


async def setup(bot: commands.Bot):
    """Функция для загрузки кога"""
    await bot.add_cog(BanCommands(bot))
    print("✅ Ког ban_commands загружен")