import discord
from discord.ext import commands
from discord.ui import Button, View, Modal, TextInput
from config import *
from datetime import datetime
import traceback

# ID канала для логов
LOG_CHANNEL_ID = 123456789012345678  # ЗАМЕНИ ЭТО НА РЕАЛЬНЫЙ ID КАНАЛА ЛОГОВ


class GroleCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def get_moscow_time(self):
        """Получение текущего времени в МСК"""
        return datetime.utcnow()

    def format_time(self, dt):
        """Форматирование времени"""
        return f"<t:{int(dt.timestamp())}:F> (<t:{int(dt.timestamp())}:R>)"

    def get_role_tag(self, role_type, server_number):
        """Получение тега роли по типу и номеру сервера"""
        if role_type in TAG_TEMPLATES:
            return TAG_TEMPLATES[role_type].format(server=server_number)
        return f"[{server_number}]"

    async def change_nickname(self, member, role_tag, in_game_name):
        """Изменение никнейма пользователя"""
        try:
            new_nickname = f"{role_tag} {in_game_name}"

            # Ограничение длины никнейма (32 символа максимум в Discord)
            if len(new_nickname) > 32:
                new_nickname = new_nickname[:29] + "..."

            await member.edit(nick=new_nickname)
            return True
        except discord.Forbidden:
            print(f"❌ Нет прав изменить ник у {member.name}")
            return False
        except Exception as e:
            print(f"❌ Ошибка изменения ника: {e}")
            return False

    async def log_to_channel(self, guild, title, description, color, fields=None):
        """Логирование в канал"""
        try:
            log_channel = guild.get_channel(LOG_CHANNEL_ID)
            if not log_channel:
                print(f"❌ Канал логов не найден (ID: {LOG_CHANNEL_ID})")
                return

            embed = discord.Embed(
                title=title,
                description=description,
                color=color,
                timestamp=self.get_moscow_time()
            )

            if fields:
                for name, value, inline in fields:
                    embed.add_field(name=name, value=value, inline=inline)

            embed.set_footer(text="Время по МСК")
            await log_channel.send(embed=embed)

        except Exception as e:
            print(f"❌ Ошибка логирования: {e}")

    # ============ КОМАНДА ДЛЯ АДМИНИСТРАЦИИ ============
    @commands.hybrid_command(
        name="grole",
        description="Подать заявку на роль администрации проекта"
    )
    async def grole(self, ctx,
                    ник_в_игре: str,
                    должность: str,
                    сервер: str,
                    attachment1: discord.Attachment = None,
                    attachment2: discord.Attachment = None,
                    attachment3: discord.Attachment = None):
        """
        Параметры:
        ник_в_игре - Ваш никнейм в игре (Имя_Фамилия)
        должность - адм/лд/зам (администратор, лидер, заместитель)
        сервер - номер сервера (01-21)
        attachment1-3 - скриншоты доказательства (1-3 файла)
        """

        # Проверка ника в игре (должен содержать _)
        if '_' not in ник_в_игре:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Ник в игре должен быть в формате **Имя_Фамилия**",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Проверка номера сервера
        if сервер not in APPLICATION_ROLES:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Номер сервера должен быть от **01** до **21**",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Проверка должности
        должность_нижний = должность.lower()
        if должность_нижний not in ROLE_KEYWORDS:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Должность `{должность}` не найдена.\n"
                            f"Доступно: **адм**, **лд**, **зам**",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        role_type = ROLE_KEYWORDS[должность_нижний]

        # Проверяем, что это не роль игрока
        if role_type == "игрок":
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Для роли игрока используйте другие команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Получаем ID общей роли администрации
        if role_type not in ADMINISTRATION_ROLES:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Роль `{role_type}` не настроена в конфигурации",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # ID роли администрации
        admin_role_id = ADMINISTRATION_ROLES[role_type]

        # ID роли сервера
        server_role_id = APPLICATION_ROLES[сервер]["role_id"]

        # Генерируем тег
        role_tag = self.get_role_tag(role_type, сервер)
        new_nickname = f"{role_tag} {ник_в_игре}"

        # Проверка длины никнейма
        if len(new_nickname) > 32:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Слишком длинный никнейм. Сократите Имя_Фамилия",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Проверка вложений
        attachments = [att for att in [attachment1, attachment2, attachment3] if att is not None]

        if not attachments:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Прикрепите **минимум 1 скриншот** (максимум 3)",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        for att in attachments:
            if not any(ext in att.filename.lower() for ext in ['.png', '.jpg', '.jpeg', '.gif']):
                embed = discord.Embed(
                    title="❌ ОШИБКА",
                    description="Все вложения должны быть изображениями (PNG, JPG, GIF)",
                    color=COLORS["ERROR"]
                )
                await ctx.send(embed=embed, ephemeral=True)
                return

        # Получаем роли из Discord
        admin_role = ctx.guild.get_role(admin_role_id)
        server_role = ctx.guild.get_role(server_role_id)

        if not admin_role:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Роль администрации не найдена на сервере",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        if not server_role:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Роль сервера не найдена на сервере",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Логируем отправку заявки
        await self.log_to_channel(
            guild=ctx.guild,
            title="📋 НОВАЯ ЗАЯВКА НА ДОЛЖНОСТЬ",
            description=f"Пользователь подал заявку на роль администрации",
            color=COLORS["INFO"],
            fields=[
                ("👤 Пользователь", f"{ctx.author.mention}\n`{str(ctx.author)}`", True),
                ("🎮 Ник в игре", f"`{ник_в_игре}`", True),
                ("🎭 Запрошенная роль", f"**{role_type.upper()} | Сервер {сервер}**", True),
                ("🏷️ Будет выдан тег", f"`{role_tag}`", True),
                ("📝 Новый никнейм", f"`{new_nickname}`", True),
                ("🖥️ Сервер", f"**{сервер}**", True),
                ("🆔 Discord ID", f"`{ctx.author.id}`", False),
                ("📎 Скриншотов", f"**{len(attachments)}**", True),
                ("⏰ Время подачи", f"<t:{int(self.get_moscow_time().timestamp())}:T>", True)
            ]
        )

        # Создание заявки
        embed = discord.Embed(
            title=f"📋 ЗАЯВКА НА ДОЛЖНОСТЬ",
            color=COLORS["INFO"],
            timestamp=self.get_moscow_time()
        )

        embed.add_field(name="👤 Discord пользователь",
                        value=f"{ctx.author.mention}\n`{str(ctx.author)}`",
                        inline=True)

        embed.add_field(name="🎮 Ник в игре",
                        value=f"`{ник_в_игре}`",
                        inline=True)

        # Показываем обе роли
        embed.add_field(name="🎭 Запрошенные роли",
                        value=f"{admin_role.mention} + {server_role.mention}\n"
                              f"**{role_type.upper()} | Сервер {сервер}**",
                        inline=False)

        embed.add_field(name="🏷️ Будет выдан тег",
                        value=f"`{role_tag}`",
                        inline=True)

        embed.add_field(name="📝 Новый никнейм",
                        value=f"`{new_nickname}`",
                        inline=True)

        # Добавляем скриншоты
        proof_text = "\n".join([f"[Скриншот {i + 1}]({att.url})" for i, att in enumerate(attachments)])
        embed.add_field(name="📎 Доказательства", value=proof_text, inline=False)

        embed.add_field(name="📅 Подана",
                        value=f"<t:{int(self.get_moscow_time().timestamp())}:T>",
                        inline=True)

        embed.add_field(name="📊 Статус", value="⏳ **ОЖИДАЕТ РАССМОТРЕНИЯ**", inline=False)

        # Добавляем первое изображение как превью
        if attachments:
            embed.set_image(url=attachments[0].url)

        embed.set_footer(text="Время указано по МСК")

        # Кнопки
        view = GroleView(
            server=сервер,
            user_id=ctx.author.id,
            admin_role_id=admin_role_id,
            server_role_id=server_role_id,
            role_tag=role_tag,
            in_game_name=ник_в_игре,
            role_type=role_type,
            log_channel_id=LOG_CHANNEL_ID
        )

        # Отправка в канал заявок
        channel = self.bot.get_channel(APPLICATION_CHANNEL)
        if channel:
            await channel.send(embed=embed, view=view)

            # Ответ пользователю
            success_embed = discord.Embed(
                title="✅ ЗАЯВКА ОТПРАВЛЕНА",
                description=f"Ваша заявка на должность **{role_type}** отправлена на рассмотрение.",
                color=COLORS["SUCCESS"]
            )
            success_embed.add_field(name="Тег", value=f"`{role_tag}`")
            success_embed.add_field(name="Новый никнейм", value=f"`{new_nickname}`")
            success_embed.add_field(name="Будут выданы роли", value=f"{admin_role.mention} + {server_role.mention}")
            await ctx.send(embed=success_embed, ephemeral=True)
        else:
            error_embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Канал для заявок не найден",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=error_embed, ephemeral=True)


# ============ VIEW ДЛЯ /grole ============
class GroleView(View):
    def __init__(self, server, user_id, admin_role_id, server_role_id, role_tag, in_game_name, role_type,
                 log_channel_id):
        super().__init__(timeout=None)
        self.server = server
        self.user_id = user_id
        self.admin_role_id = admin_role_id
        self.server_role_id = server_role_id
        self.role_tag = role_tag
        self.in_game_name = in_game_name
        self.role_type = role_type
        self.log_channel_id = log_channel_id

    async def log_action(self, interaction, action, reason=None, nickname_changed=False):
        """Логирование действия"""
        try:
            log_channel = interaction.guild.get_channel(self.log_channel_id)
            if not log_channel:
                return

            member = interaction.guild.get_member(self.user_id)
            new_nickname = f"{self.role_tag} {self.in_game_name}"

            embed = discord.Embed(
                title=f"📝 ДЕЙСТВИЕ С ЗАЯВКОЙ: {action}",
                color=COLORS["SUCCESS"] if action == "ОДОБРЕНО" else COLORS["ERROR"],
                timestamp=datetime.utcnow()
            )

            embed.add_field(name="👤 Пользователь",
                            value=f"{member.mention if member else 'Не найден'}",
                            inline=True)

            embed.add_field(name="🎮 Исходный ник",
                            value=f"`{self.in_game_name}`",
                            inline=True)

            embed.add_field(name="🎭 Должность",
                            value=f"**{self.role_type.upper()} | Сервер {self.server}**",
                            inline=True)

            embed.add_field(name="🏷️ Выдан тег",
                            value=f"`{self.role_tag}`",
                            inline=True)

            embed.add_field(name="📝 Новый никнейм",
                            value=f"`{new_nickname}`" if nickname_changed else "❌ Не изменен",
                            inline=True)

            embed.add_field(name="🛡️ Модератор",
                            value=f"{interaction.user.mention}\n`{str(interaction.user)}`",
                            inline=True)

            if reason:
                embed.add_field(name="📝 Причина",
                                value=reason,
                                inline=False)

            embed.add_field(name="⏰ Время",
                            value=f"<t:{int(datetime.utcnow().timestamp())}:T>",
                            inline=True)

            await log_channel.send(embed=embed)

        except Exception as e:
            print(f"❌ Ошибка логирования: {e}")

    @discord.ui.button(label="✅ Одобрить", style=discord.ButtonStyle.green, custom_id="grole_approve")
    async def approve_callback(self, interaction: discord.Interaction, button: Button):
        user_roles = [role.id for role in interaction.user.roles]
        if not any(role in MODERATOR_ROLES + ADMIN_ROLES for role in user_roles):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Только модераторы могут одобрять заявки",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        guild = interaction.guild
        member = guild.get_member(self.user_id)

        if not member:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Пользователь не найден на сервере",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # Получаем роли
        server_role = guild.get_role(self.server_role_id)
        admin_role = guild.get_role(self.admin_role_id)

        if not server_role:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Роль сервера не найдена",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        if not admin_role:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Роль администрации не найдена",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        try:
            # Выдаем обе роли
            await member.add_roles(server_role, admin_role)

            # Изменяем никнейм
            cog = interaction.client.get_cog("GroleCommands")
            nickname_changed = False
            new_nickname = f"{self.role_tag} {self.in_game_name}"

            if cog:
                nickname_changed = await cog.change_nickname(member, self.role_tag, self.in_game_name)

            # Логируем действие
            await self.log_action(interaction, "ОДОБРЕНО", nickname_changed=nickname_changed)

            # Обновление заявки
            embed = interaction.message.embeds[0]
            embed.color = COLORS["SUCCESS"]

            for i, field in enumerate(embed.fields):
                if field.name == "📊 Статус":
                    embed.set_field_at(i, name="📊 СтатуС",
                                       value="✅ **ОДОБРЕНО**", inline=False)
                    break

            embed.add_field(name="🛡️ Проверил", value=interaction.user.mention, inline=True)
            embed.add_field(name="🏷️ Выдан тег", value=f"`{self.role_tag}`", inline=True)
            embed.add_field(name="📝 Новый никнейм",
                            value=f"`{new_nickname}`" if nickname_changed else "❌ Не изменен",
                            inline=True)
            embed.add_field(name="🎭 Выданы роли",
                            value=f"{admin_role.mention} + {server_role.mention}",
                            inline=False)
            embed.add_field(name="⏰ Проверено",
                            value=f"<t:{int(datetime.utcnow().timestamp())}:T>",
                            inline=True)

            await interaction.message.edit(embed=embed, view=None)

            # Ответ модератору
            success_embed = discord.Embed(
                title="✅ ЗАЯВКА ОДОБРЕНА",
                description=f"Роли выданы {member.mention}",
                color=COLORS["SUCCESS"]
            )
            success_embed.add_field(name="Тег", value=f"`{self.role_tag}`")
            success_embed.add_field(name="Новый никнейм", value=f"`{new_nickname}`")
            success_embed.add_field(name="Выданы роли",
                                    value=f"• {admin_role.mention}\n• {server_role.mention}")
            await interaction.response.send_message(embed=success_embed, ephemeral=True)

            # Уведомление пользователю
            try:
                user_embed = discord.Embed(
                    title="🎉 ЗАЯВКА ОДОБРЕНА!",
                    description=f"Ваша заявка на должность **{self.role_type}** была одобрена!",
                    color=COLORS["SUCCESS"]
                )
                user_embed.add_field(name="🏷️ Ваш тег", value=f"`{self.role_tag}`")
                user_embed.add_field(name="📝 Ваш новый никнейм", value=f"`{new_nickname}`")
                user_embed.add_field(name="🎭 Выданы роли",
                                     value=f"• {admin_role.mention}\n• {server_role.mention}")
                user_embed.add_field(name="🛡️ Модератор", value=interaction.user.name)
                await member.send(embed=user_embed)
            except:
                pass

        except discord.Forbidden as e:
            if "Missing Permissions" in str(e):
                embed = discord.Embed(
                    title="❌ ОШИБКА ПРАВ",
                    description="У бота нет прав выдать роли или изменить никнейм",
                    color=COLORS["ERROR"]
                )
            else:
                embed = discord.Embed(
                    title="❌ ОШИБКА",
                    description=f"Ошибка Discord: {str(e)[:100]}",
                    color=COLORS["ERROR"]
                )
            await interaction.response.send_message(embed=embed, ephemeral=True)
        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            traceback.print_exc()

    @discord.ui.button(label="❌ Отклонить", style=discord.ButtonStyle.red, custom_id="grole_reject")
    async def reject_callback(self, interaction: discord.Interaction, button: Button):
        user_roles = [role.id for role in interaction.user.roles]
        if not any(role in MODERATOR_ROLES + ADMIN_ROLES for role in user_roles):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Только модераторы могут отклонять заявки",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        modal = GroleRejectModal(self.server, self.user_id, self.role_tag, self.in_game_name, self.role_type,
                                 self.log_channel_id)
        await interaction.response.send_modal(modal)


# ============ МОДАЛЬНОЕ ОКНО ОТКАЗА ============
class GroleRejectModal(Modal, title="Отклонение заявки"):
    def __init__(self, server, user_id, role_tag, in_game_name, role_type, log_channel_id):
        super().__init__()
        self.server = server
        self.user_id = user_id
        self.role_tag = role_tag
        self.in_game_name = in_game_name
        self.role_type = role_type
        self.log_channel_id = log_channel_id

        self.reason = TextInput(
            label="Причина отказа",
            placeholder="Укажите причину отклонения заявки...",
            style=discord.TextStyle.paragraph,
            required=True,
            max_length=500
        )
        self.add_item(self.reason)

    async def log_rejection(self, interaction, reason):
        """Логирование отклонения"""
        try:
            log_channel = interaction.guild.get_channel(self.log_channel_id)
            if not log_channel:
                return

            member = interaction.guild.get_member(self.user_id)
            new_nickname = f"{self.role_tag} {self.in_game_name}"

            embed = discord.Embed(
                title="📝 ЗАЯВКА ОТКЛОНЕНА",
                color=COLORS["ERROR"],
                timestamp=datetime.utcnow()
            )

            embed.add_field(name="👤 Пользователь",
                            value=f"{member.mention if member else 'Не найден'}",
                            inline=True)

            embed.add_field(name="🎮 Исходный ник",
                            value=f"`{self.in_game_name}`",
                            inline=True)

            embed.add_field(name="🎭 Должность",
                            value=f"**{self.role_type.upper()} | Сервер {self.server}**",
                            inline=True)

            embed.add_field(name="🏷️ Запрашиваемый тег",
                            value=f"`{self.role_tag}`",
                            inline=True)

            embed.add_field(name="📝 Запрашиваемый ник",
                            value=f"`{new_nickname}`",
                            inline=True)

            embed.add_field(name="🛡️ Модератор",
                            value=f"{interaction.user.mention}\n`{str(interaction.user)}`",
                            inline=True)

            embed.add_field(name="📝 Причина отказа",
                            value=reason,
                            inline=False)

            embed.add_field(name="⏰ Время",
                            value=f"<t:{int(datetime.utcnow().timestamp())}:T>",
                            inline=True)

            await log_channel.send(embed=embed)

        except Exception as e:
            print(f"❌ Ошибка логирования: {e}")

    async def on_submit(self, interaction: discord.Interaction):
        try:
            # Логируем отклонение
            await self.log_rejection(interaction, self.reason.value)

            # Обновление заявки в канале
            embed = interaction.message.embeds[0]
            embed.color = COLORS["ERROR"]

            for i, field in enumerate(embed.fields):
                if field.name == "📊 Статус":
                    embed.set_field_at(i, name="📊 Статус",
                                       value="❌ **ОТКЛОНЕНО**", inline=False)
                    break

            embed.add_field(name="🛡️ Отклонил", value=interaction.user.mention, inline=True)
            embed.add_field(name="📝 Причина", value=self.reason.value, inline=False)
            embed.add_field(name="⏰ Отклонено",
                            value=f"<t:{int(datetime.utcnow().timestamp())}:T>",
                            inline=True)

            await interaction.message.edit(embed=embed, view=None)

            # Ответ модератору
            embed = discord.Embed(
                title="✅ ЗАЯВКА ОТКЛОНЕНА",
                description=f"Заявка отклонена. Причина отправлена пользователю.",
                color=COLORS["SUCCESS"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)

            # Уведомление пользователю
            guild = interaction.guild
            member = guild.get_member(self.user_id)
            new_nickname = f"{self.role_tag} {self.in_game_name}"

            if member:
                try:
                    reject_embed = discord.Embed(
                        title="❌ ЗАЯВКА ОТКЛОНЕНА",
                        description=f"Ваша заявка на должность была отклонена.",
                        color=COLORS["ERROR"]
                    )
                    reject_embed.add_field(name="🏷️ Запрашиваемый тег", value=f"`{self.role_tag}`")
                    reject_embed.add_field(name="📝 Запрашиваемый ник", value=f"`{new_nickname}`")
                    reject_embed.add_field(name="📝 Причина", value=self.reason.value)
                    reject_embed.add_field(name="🛡️ Модератор", value=interaction.user.name)
                    await member.send(embed=reject_embed)
                except:
                    pass

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            traceback.print_exc()


async def setup(bot):
    """Функция для загрузки кога в бота"""
    await bot.add_cog(GroleCommands(bot))