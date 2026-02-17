import discord
from discord.ext import commands
from discord.ui import Button, View, Modal, TextInput
from config import *
from datetime import datetime
import traceback


class Applications(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.pending_apps = {}

    def get_moscow_time(self):
        """Получение текущего времени в МСК"""
        utc_time = datetime.utcnow()
        # МСК = UTC+3
        moscow_time = utc_time.replace(hour=(utc_time.hour + 3) % 24)
        return moscow_time

    def format_moscow_time(self, dt):
        """Форматирование времени в МСК"""
        moscow_dt = dt.replace(hour=(dt.hour + 3) % 24) if dt.tzinfo is None else dt
        return f"<t:{int(moscow_dt.timestamp())}:F> (<t:{int(moscow_dt.timestamp())}:R>)"

    async def log_role_action(self, guild, user_id, username, role_id, role_name,
                              action, moderator_id=None, moderator_name=None, reason=None):
        """Логирование действий с ролями в БД и канал"""
        try:
            # Сохраняем в базу данных
            self.bot.db.log_role_action(
                user_id=user_id,
                username=username,
                role_id=role_id,
                role_name=role_name,
                action=action,
                moderator_id=moderator_id,
                moderator_name=moderator_name,
                reason=reason,
                guild_id=guild.id
            )

            # Отправляем в канал логов
            log_channel = guild.get_channel(LOG_CHANNELS["ROLES"])
            if log_channel:
                moscow_time = self.get_moscow_time()

                embed = discord.Embed(
                    title="📝 ЛОГ: ДЕЙСТВИЕ С РОЛЬЮ",
                    color=COLORS["ROLES"],
                    timestamp=moscow_time
                )

                action_text = "✅ Выдана" if action == "add" else "❌ Снята"
                embed.add_field(name="Действие", value=f"{action_text} роль **{role_name}**", inline=False)
                embed.add_field(name="Пользователь", value=f"<@{user_id}> ({username})", inline=True)

                if moderator_id:
                    embed.add_field(name="Модератор", value=f"<@{moderator_id}> ({moderator_name})", inline=True)

                if reason:
                    embed.add_field(name="Причина", value=reason, inline=False)

                embed.add_field(name="ID роли", value=f"`{role_id}`", inline=True)
                embed.add_field(name="Время", value=self.format_moscow_time(moscow_time), inline=True)

                await log_channel.send(embed=embed)

        except Exception as e:
            print(f"❌ Ошибка логирования действия с ролью: {e}")

    # ============ ЗАЯВКА С ФОТО ============
    @commands.hybrid_command(name="mn", description="Подать заявку с фото-доказательством")
    async def mn(self, ctx, server: str, attachment: discord.Attachment):
        if server not in APPLICATION_ROLES:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Сервер `{server}` не найден.\nДоступно: {', '.join(APPLICATION_ROLES.keys())}",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        if not any(ext in attachment.filename.lower() for ext in ['.png', '.jpg', '.jpeg', '.gif']):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Прикрепите изображение (PNG, JPG, GIF)",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        role_data = APPLICATION_ROLES[server]
        role = ctx.guild.get_role(role_data["role_id"])

        if not role:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Роль не найдена на сервере",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Сохраняем заявку в БД
        try:
            app_id = self.bot.db.add_application(
                user_id=ctx.author.id,
                username=str(ctx.author),
                server_number=server,
                guild_id=ctx.guild.id
            )
        except Exception as e:
            print(f"❌ Ошибка сохранения заявки в БД: {e}")
            app_id = None

        # Создание заявки
        moscow_time = self.get_moscow_time()

        embed = discord.Embed(
            title=f"📋 ЗАЯВКА НА СЕРВЕР {server}",
            color=COLORS["INFO"],
            timestamp=moscow_time
        )

        embed.add_field(name="👤 Пользователь",
                        value=f"{ctx.author.mention}\n`{str(ctx.author)}`",
                        inline=True)
        embed.add_field(name="🎭 Запрошена роль", value=role.mention, inline=True)
        embed.add_field(name="🆔 ID", value=f"`{ctx.author.id}`", inline=True)
        embed.add_field(name="📎 Доказательство", value=f"[Ссылка]({attachment.url})", inline=False)
        embed.add_field(name="📅 Подана",
                        value=f"<t:{int(moscow_time.timestamp())}:T>",
                        inline=True)
        embed.add_field(name="📊 Статус", value="⏳ **ОЖИДАЕТ РАССМОТРЕНИЯ**", inline=False)

        if app_id:
            embed.add_field(name="🆔 ID заявки", value=f"`#{app_id}`", inline=True)

        embed.set_image(url=attachment.url)
        embed.set_footer(text="Время указано по МСК")

        # Кнопки
        view = ApplicationView(server, ctx.author.id, role.id, app_id, self.bot.db)

        # Отправка в канал заявок
        channel = self.bot.get_channel(APPLICATION_CHANNEL)
        if channel:
            msg = await channel.send(embed=embed, view=view)
            self.pending_apps[msg.id] = {
                "user_id": ctx.author.id,
                "server": server,
                "role_id": role.id,
                "app_id": app_id
            }

            # Ответ пользователю
            success_embed = discord.Embed(
                title="✅ ЗАЯВКА ОТПРАВЛЕНА",
                description=f"Ваша заявка на сервер {server} отправлена на рассмотрение.",
                color=COLORS["SUCCESS"]
            )
            await ctx.send(embed=success_embed, ephemeral=True)
        else:
            error_embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Канал для заявок не найден",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=error_embed, ephemeral=True)

    # ============ ЗАЯВКА С ТЕКСТОМ ============
    @commands.hybrid_command(name="c", description="Подать заявку с текстовым доказательством (мин. 60 символов)")
    async def c(self, ctx, server: str, *, proof: str):
        if server not in APPLICATION_ROLES:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Сервер `{server}` не найден",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        if len(proof) < 60:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Доказательство должно быть не менее **60 символов**",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        role_data = APPLICATION_ROLES[server]
        role = ctx.guild.get_role(role_data["role_id"])

        if not role:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Роль не найдена",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Сохраняем заявку в БД
        try:
            app_id = self.bot.db.add_application(
                user_id=ctx.author.id,
                username=str(ctx.author),
                server_number=server,
                guild_id=ctx.guild.id
            )
        except Exception as e:
            print(f"❌ Ошибка сохранения заявки в БД: {e}")
            app_id = None

        # Создание заявки
        moscow_time = self.get_moscow_time()

        embed = discord.Embed(
            title=f"📝 ЗАЯВКА НА СЕРВЕР {server} (ТЕКСТ)",
            color=COLORS["INFO"],
            timestamp=moscow_time
        )

        embed.add_field(name="👤 Пользователь",
                        value=f"{ctx.author.mention}\n`{str(ctx.author)}`",
                        inline=True)
        embed.add_field(name="🎭 Запрошена роль", value=role.mention, inline=True)
        embed.add_field(name="📝 Доказательство",
                        value=proof[:500] + ("..." if len(proof) > 500 else ""),
                        inline=False)
        embed.add_field(name="📅 Подана",
                        value=f"<t:{int(moscow_time.timestamp())}:T>",
                        inline=True)
        embed.add_field(name="📊 Статус", value="⏳ **ОЖИДАЕТ РАССМОТРЕНИЯ**", inline=False)

        if app_id:
            embed.add_field(name="🆔 ID заявки", value=f"`#{app_id}`", inline=True)

        embed.set_footer(text="Время указано по МСК")

        # Кнопки
        view = ApplicationView(server, ctx.author.id, role.id, app_id, self.bot.db)

        # Отправка
        channel = self.bot.get_channel(APPLICATION_CHANNEL)
        if channel:
            msg = await channel.send(embed=embed, view=view)
            self.pending_apps[msg.id] = {
                "user_id": ctx.author.id,
                "server": server,
                "role_id": role.id,
                "app_id": app_id
            }

            success_embed = discord.Embed(
                title="✅ ЗАЯВКА ОТПРАВЛЕНА",
                description="Заявка отправлена на рассмотрение.",
                color=COLORS["SUCCESS"]
            )
            await ctx.send(embed=success_embed, ephemeral=True)
        else:
            error_embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Канал для заявок не найден",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=error_embed, ephemeral=True)


# ============ КНОПКИ ДЛЯ ЗАЯВОК ============
class ApplicationView(View):
    def __init__(self, server, user_id, role_id, app_id, db):
        super().__init__(timeout=None)
        self.server = server
        self.user_id = user_id
        self.role_id = role_id
        self.app_id = app_id
        self.db = db

    @discord.ui.button(label="✅ Одобрить", style=discord.ButtonStyle.green, custom_id="approve_app")
    async def approve_callback(self, interaction: discord.Interaction, button: Button):
        # Проверка модератора
        user_roles = [role.id for role in interaction.user.roles]
        if not any(role in MODERATOR_ROLES + ADMIN_ROLES for role in user_roles):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Только модераторы могут одобрять заявки",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # Выдача роли
        guild = interaction.guild
        member = guild.get_member(self.user_id)
        role = guild.get_role(self.role_id)

        if not member:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Пользователь не найден на сервере",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        if not role:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Роль не найдена",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        try:
            # Выдаем роль
            await member.add_roles(role)

            # Обновляем заявку в БД
            if self.app_id:
                self.db.update_application(
                    app_id=self.app_id,
                    status="approved",
                    moderator_id=interaction.user.id,
                    moderator_name=str(interaction.user),
                    reason="Заявка одобрена"
                )

            # Логируем в канал и БД
            cog = interaction.client.get_cog("Applications")
            if cog:
                await cog.log_role_action(
                    guild=guild,
                    user_id=member.id,
                    username=str(member),
                    role_id=role.id,
                    role_name=role.name,
                    action="add",
                    moderator_id=interaction.user.id,
                    moderator_name=str(interaction.user),
                    reason="Заявка одобрена"
                )

            # Обновление заявки
            embed = interaction.message.embeds[0]
            embed.color = COLORS["SUCCESS"]
            for i, field in enumerate(embed.fields):
                if field.name == "📊 Статус":
                    embed.set_field_at(i, name="📊 Статус",
                                       value="✅ **ОДОБРЕНО**", inline=False)
                    break

            embed.add_field(name="🛡️ Проверил", value=interaction.user.mention, inline=True)
            embed.add_field(name="⏰ Проверено",
                            value=f"<t:{int(datetime.utcnow().timestamp())}:T>",
                            inline=True)

            await interaction.message.edit(embed=embed, view=None)

            # Ответ модератору
            success_embed = discord.Embed(
                title="✅ ЗАЯВКА ОДОБРЕНА",
                description=f"Роль {role.mention} выдана {member.mention}",
                color=COLORS["SUCCESS"]
            )
            await interaction.response.send_message(embed=success_embed, ephemeral=True)

            # Уведомление пользователю
            try:
                user_embed = discord.Embed(
                    title="🎉 ЗАЯВКА ОДОБРЕНА!",
                    description=f"Ваша заявка на сервер **{self.server}** была одобрена!",
                    color=COLORS["SUCCESS"]
                )
                user_embed.add_field(name="🎭 Роль", value=role.mention)
                user_embed.add_field(name="🛡️ Модератор", value=interaction.user.name)
                await member.send(embed=user_embed)
            except:
                pass

        except discord.Forbidden:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="У бота нет прав выдать роль",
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

    @discord.ui.button(label="❌ Отклонить", style=discord.ButtonStyle.red, custom_id="reject_app")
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

        modal = RejectModal(self.server, self.user_id, self.app_id, self.db)
        await interaction.response.send_modal(modal)


# ============ МОДАЛЬНОЕ ОКНО ДЛЯ ОТКАЗА ============
class RejectModal(Modal, title="Отклонение заявки"):
    def __init__(self, server, user_id, app_id, db):
        super().__init__()
        self.server = server
        self.user_id = user_id
        self.app_id = app_id
        self.db = db

        self.reason = TextInput(
            label="Причина отказа",
            placeholder="Укажите причину отклонения заявки...",
            style=discord.TextStyle.paragraph,
            required=True,
            max_length=500
        )
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            # Обновляем заявку в БД
            if self.app_id:
                self.db.update_application(
                    app_id=self.app_id,
                    status="rejected",
                    moderator_id=interaction.user.id,
                    moderator_name=str(interaction.user),
                    reason=self.reason.value
                )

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

            if member:
                try:
                    reject_embed = discord.Embed(
                        title="❌ ЗАЯВКА ОТКЛОНЕНА",
                        description=f"Ваша заявка на сервер **{self.server}** была отклонена.",
                        color=COLORS["ERROR"]
                    )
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


# ============ ОБЯЗАТЕЛЬНАЯ ФУНКЦИЯ ДЛЯ ЗАГРУЗКИ КОГА ============
async def setup(bot):
    """Функция для загрузки кога в бота - ОБЯЗАТЕЛЬНА ДЛЯ РАБОТЫ"""
    await bot.add_cog(Applications(bot))