import discord
from discord import app_commands
from discord.ext import commands, tasks
from datetime import datetime, timedelta
from typing import Optional
from database import db


class WarnView(discord.ui.View):
    def __init__(self, warning_id: int):
        super().__init__(timeout=None)
        self.warning_id = warning_id

    @discord.ui.button(label="✅ Сменил", style=discord.ButtonStyle.success, custom_id="fixed_btn")
    async def fixed_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        warning = db.get_profile_warning_by_id(self.warning_id)
        if not warning:
            await interaction.response.send_message("❌ Предупреждение не найдено!", ephemeral=True)
            return

        # Получаем пользователя
        try:
            user = await self.bot.fetch_user(warning['user_id'])
        except:
            user = None

        # Обновляем статус в БД
        db.set_profile_warning_status(self.warning_id, "fixed")

        # Добавляем в историю
        db.add_profile_violation_history(
            warning_id=self.warning_id,
            user_id=warning['user_id'],
            username=warning['username'],
            violation_field=warning['violation_field'],
            old_value="Неизвестно",
            new_value="Исправлено",
            action="fixed",
            moderator_action="Пользователь сам исправил"
        )

        # Отключаем кнопки
        for child in self.children:
            child.disabled = True
        await interaction.message.edit(view=self)

        # Отправляем сообщение в тот же канал
        embed = discord.Embed(
            title="✅ НАРУШЕНИЕ ИСПРАВЛЕНО!",
            description=f"Пользователь {warning['username']} исправил нарушение.",
            color=discord.Color.green(),
            timestamp=datetime.now()
        )
        embed.add_field(name="Нарушение", value=warning['violation_field'], inline=True)
        embed.add_field(name="Статус", value="✅ Исправлено", inline=True)

        await interaction.channel.send(embed=embed)

        # Отправляем уведомление пользователю в ЛС
        if user:
            try:
                dm_embed = discord.Embed(
                    title="✅ Вы исправили нарушение!",
                    description="Спасибо за оперативное исправление нарушения.",
                    color=discord.Color.green()
                )
                dm_embed.add_field(name="Нарушение", value=warning['violation_field'])
                await user.send(embed=dm_embed)
            except:
                pass

        await interaction.response.send_message("✅ Спасибо за исправление!", ephemeral=True)

    @discord.ui.button(label="❌ Не сменил", style=discord.ButtonStyle.danger, custom_id="not_fixed_btn")
    async def not_fixed_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        warning = db.get_profile_warning_by_id(self.warning_id)
        if not warning:
            await interaction.response.send_message("❌ Предупреждение не найдено!", ephemeral=True)
            return

        # Получаем пользователя
        try:
            user = await self.bot.fetch_user(warning['user_id'])
        except:
            user = None

        # Обновляем статус в БД
        db.set_profile_warning_status(self.warning_id, "not_fixed")

        # Добавляем в историю
        db.add_profile_violation_history(
            warning_id=self.warning_id,
            user_id=warning['user_id'],
            username=warning['username'],
            violation_field=warning['violation_field'],
            old_value="Неизвестно",
            new_value="Не исправлено",
            action="not_fixed",
            moderator_action="Пользователь не исправил"
        )

        # Отключаем кнопки
        for child in self.children:
            child.disabled = True
        await interaction.message.edit(view=self)

        # Отправляем сообщение в тот же канал
        embed = discord.Embed(
            title="❌ НАРУШЕНИЕ НЕ ИСПРАВЛЕНО!",
            description=f"Пользователь {warning['username']} не исправил нарушение.",
            color=discord.Color.red(),
            timestamp=datetime.now()
        )
        embed.add_field(name="Нарушение", value=warning['violation_field'], inline=True)
        embed.add_field(name="Статус", value="❌ Не исправлено", inline=True)

        await interaction.channel.send(embed=embed)

        # Отправляем уведомление пользователю в ЛС
        if user:
            try:
                dm_embed = discord.Embed(
                    title="❌ Вы не исправили нарушение!",
                    description="Вы не успели исправить нарушение в установленный срок.",
                    color=discord.Color.red()
                )
                dm_embed.add_field(name="Нарушение", value=warning['violation_field'])
                dm_embed.add_field(name="Модератор", value=f"<@{warning['moderator_id']}>", inline=False)
                dm_embed.add_field(name="Последствия", value="К вам будут применены дополнительные меры наказания.",
                                   inline=False)
                await user.send(embed=dm_embed)
            except:
                pass

        await interaction.response.send_message(
            f"⚠️ Пользователь {warning['username']} не исправил нарушение.\n"
            f"Нарушение: {warning['violation_field']}\n\n"
            f"**Рекомендуемые действия:**\n"
            f"• Выдать предупреждение `/warn {warning['user_id']} Не исправлено нарушение`\n"
            f"• Выдать мут `/mute {warning['user_id']} 30m`",
            ephemeral=True
        )


class UserWarnCommand(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.check_expired_warnings.start()

    @tasks.loop(minutes=1)
    async def check_expired_warnings(self):
        """Проверка истекших предупреждений"""
        try:
            expired_warnings = db.get_expired_profile_warnings()

            for warning in expired_warnings:
                if warning['status'] == 'pending':
                    # Получаем пользователя
                    try:
                        user = await self.bot.fetch_user(warning['user_id'])
                    except:
                        user = None

                    # Помечаем как неисправленное в БД
                    db.set_profile_warning_status(warning['id'], "not_fixed")

                    # Добавляем в историю
                    db.add_profile_violation_history(
                        warning_id=warning['id'],
                        user_id=warning['user_id'],
                        username=warning['username'],
                        violation_field=warning['violation_field'],
                        old_value="Неизвестно",
                        new_value="Время вышло",
                        action="not_fixed",
                        moderator_action="Время на исправление истекло"
                    )

                    # Отправляем уведомление в канал
                    channel = self.bot.get_channel(warning['warning_channel_id'])
                    if channel:
                        embed = discord.Embed(
                            title="⏰ Время на исправление истекло!",
                            description=f"Пользователь {warning['username']} не успел исправить нарушение.",
                            color=discord.Color.red(),
                            timestamp=datetime.now()
                        )
                        embed.add_field(name="Нарушение", value=warning['violation_field'], inline=True)
                        embed.add_field(name="Модератор", value=f"<@{warning['moderator_id']}>", inline=True)
                        embed.add_field(name="Статус", value="❌ Не исправлено (время вышло)", inline=False)

                        await channel.send(embed=embed)

                    # Отправляем уведомление пользователю в ЛС
                    if user:
                        try:
                            dm_embed = discord.Embed(
                                title="⏰ Время на исправление истекло!",
                                description="Вы не успели исправить нарушение в установленный срок.",
                                color=discord.Color.red()
                            )
                            dm_embed.add_field(name="Нарушение", value=warning['violation_field'])
                            dm_embed.add_field(name="Последствия",
                                               value="К вам будут применены дополнительные меры наказания.",
                                               inline=False)
                            await user.send(embed=dm_embed)
                        except:
                            pass

        except Exception as e:
            print(f"Ошибка в check_expired_warnings: {e}")

    @check_expired_warnings.before_loop
    async def before_check_expired_warnings(self):
        await self.bot.wait_until_ready()

    # ========== КОМАНДА USERWARN ==========
    @app_commands.command(name="userwarn", description="Выдать предупреждение о нарушении профиля")
    @app_commands.describe(
        user_id="ID пользователя",
        violation_field="Что нужно сменить (ник, обо мне и т.д.)",
        time_minutes="Время на исправление (30 или 60 минут)"
    )
    @app_commands.checks.has_permissions(moderate_members=True)
    async def userwarn(self, interaction: discord.Interaction, user_id: str,
                       violation_field: str, time_minutes: int = 30):

        # Проверяем корректность времени
        if time_minutes not in [30, 60]:
            await interaction.response.send_message("❌ Время может быть только 30 или 60 минут!", ephemeral=True)
            return

        # Пытаемся получить пользователя
        try:
            user_id_int = int(user_id)
            user = await self.bot.fetch_user(user_id_int)
        except (ValueError, discord.NotFound):
            await interaction.response.send_message("❌ Неверный ID пользователя или пользователь не найден!",
                                                    ephemeral=True)
            return

        # Проверяем, есть ли пользователь на сервере
        member = interaction.guild.get_member(user_id_int)
        if not member:
            await interaction.response.send_message("❌ Пользователь не найден на этом сервере!", ephemeral=True)
            return

        # Создаем embed для предупреждения
        embed = discord.Embed(
            title="⚠️ НАРУШЕНИЕ ОБНАРУЖЕНО!",
            description=f"Доброго времени суток! Модератор {interaction.user.mention} заметил у вас нарушение в **{violation_field}**, у вас на это есть **{time_minutes} минут**.",
            color=discord.Color.orange(),
            timestamp=datetime.now()
        )

        # Добавляем аватарку пользователя СПРАВА
        embed.set_thumbnail(url=user.display_avatar.url)

        # Добавляем информацию о нарушении
        embed.add_field(
            name="📝 Подробности нарушения",
            value=f"**Что нужно сменить:** {violation_field}",
            inline=False
        )

        embed.add_field(
            name="⏰ Время на исправление",
            value=f"**У вас есть:** {time_minutes} минут",
            inline=True
        )

        embed.add_field(
            name="👤 Пользователь",
            value=f"{user.mention}\n`{user.name}`",
            inline=True
        )

        # Создаем таймер
        expire_time = datetime.now() + timedelta(minutes=time_minutes)
        time_left = f"<t:{int(expire_time.timestamp())}:R>"

        embed.add_field(
            name="⏳ Истекает",
            value=time_left,
            inline=True
        )

        embed.set_footer(text=f"ID пользователя: {user_id_int} | ID модератора: {interaction.user.id}")

        # Отправляем сообщение в текущий канал с упоминанием пользователя
        view = WarnView(0)  # ID будет установлено позже

        # Сохраняем сообщение для дальнейшего использования
        warning_message = await interaction.channel.send(
            content=f"||{user.mention}||",  # Упоминание пользователя
            embed=embed,
            view=view
        )

        # Сохраняем в базу данных
        warning_id = db.add_profile_warning(
            user_id=user_id_int,
            username=user.name,
            moderator_id=interaction.user.id,
            moderator_name=interaction.user.name,
            violation_field=violation_field,
            violation_details=f"Нарушение в {violation_field}",
            warning_message=f"Нарушение в {violation_field}",
            warning_channel_id=interaction.channel.id,
            time_limit_minutes=time_minutes,
            guild_id=interaction.guild.id
        )

        # Обновляем ID сообщения
        if warning_id:
            db.update_profile_warning_message_ids(
                warning_id=warning_id,
                warning_message_id=warning_message.id
            )

            # Обновляем view с правильным warning_id
            view.warning_id = warning_id
            await warning_message.edit(view=view)

        # Отправляем уведомление пользователю в ЛС
        try:
            dm_embed = discord.Embed(
                title="⚠️ ВАМ ВЫДАНО ПРЕДУПРЕЖДЕНИЕ",
                description=f"Доброго времени суток! Модератор {interaction.user.mention} заметил у вас нарушение в **{violation_field}**, у вас на это есть **{time_minutes} минут**.",
                color=discord.Color.orange()
            )

            dm_embed.set_thumbnail(url=interaction.guild.icon.url if interaction.guild.icon else None)
            dm_embed.add_field(name="Что нужно исправить", value=violation_field, inline=False)
            dm_embed.add_field(name="Время на исправление", value=f"{time_minutes} минут", inline=True)
            dm_embed.add_field(name="Модератор", value=interaction.user.name, inline=True)

            dm_embed.add_field(
                name="Как исправить",
                value=f"1. Перейдите в канал {interaction.channel.mention}\n"
                      f"2. Исправьте нарушение **{violation_field}** в течение {time_minutes} минут\n"
                      f"3. Ожидайте пока модератор изменит статус заявки.",
                inline=False
            )

            dm_embed.add_field(
                name="⚠️ Внимание!",
                value="Если вы не исправите нарушение в установленный срок, к вам будут применены дополнительные меры наказания.",
                inline=False
            )

            dm_embed.set_footer(text=f"Сервер: {interaction.guild.name}")

            await user.send(embed=dm_embed)

            # Обновляем статус в БД
            if warning_id:
                db.set_profile_warning_status(warning_id, "pending", user_notified=True)

        except discord.Forbidden:
            print(f"Не удалось отправить DM пользователю {user.name}")
            if warning_id:
                db.set_profile_warning_status(warning_id, "pending", user_notified=False)

        # Подтверждаем выполнение команды
        await interaction.response.send_message(
            f"✅ Предупреждение выдано пользователю {user.mention}!\n"
            f"**Нарушение:** {violation_field}\n"
            f"**Время на исправление:** {time_minutes} минут",
            ephemeral=True
        )

    @userwarn.error
    async def userwarn_error(self, interaction: discord.Interaction, error):
        """Обработка ошибок команды userwarn"""
        if isinstance(error, app_commands.MissingPermissions):
            await interaction.response.send_message("❌ У вас нет прав для использования этой команды!", ephemeral=True)
        else:
            await interaction.response.send_message(f"❌ Произошла ошибка: {str(error)}", ephemeral=True)
            print(f"Ошибка в команде userwarn: {error}")


async def setup(bot: commands.Bot):
    """Функция для загрузки кога"""
    await bot.add_cog(UserWarnCommand(bot))
    print("✅ Ког userwarn загружен")