import discord
from discord.ext import commands
from discord.ui import View, Button, Modal, TextInput, Select
from discord import TextStyle
import datetime
import asyncio
from typing import Optional
import config


class ReportSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.pending_reports = {}  # {report_id: report_data}
        self.report_counter = 0
        self.user_cooldowns = {}  # {user_id: timestamp}

    async def get_report_channel(self, report_type: str) -> Optional[discord.TextChannel]:
        """Получаем канал для репортов по типу"""
        channel_id = None

        if report_type == "users":
            channel_id = config.REPORTS_CONFIG["REPORTS_CHANNELS"]["USERS_REPORTS"]
        elif report_type == "moderators":
            channel_id = config.REPORTS_CONFIG["REPORTS_CHANNELS"]["MODS_REPORTS"]
        else:
            return None

        channel = self.bot.get_channel(channel_id)
        if not channel or not isinstance(channel, discord.TextChannel):
            print(f"⚠️ Канал для репортов {report_type} не найден!")
            return None

        return channel

    def check_submission_channel(self, channel_id: int) -> bool:
        """Проверяем, можно ли подавать репорт в этом канале"""
        return channel_id == config.REPORTS_CONFIG["SUBMISSION_CHANNEL"]

    def is_moderator(self, member: discord.Member) -> bool:
        """Проверяем, является ли пользователь модератором"""
        user_roles = [role.id for role in member.roles]
        moderator_roles = config.REPORTS_CONFIG["MODERATOR_ROLES"] + config.REPORTS_CONFIG["ADMIN_ROLES"]
        return any(role_id in moderator_roles for role_id in user_roles)

    def check_cooldown(self, user_id: int) -> Optional[int]:
        """Проверяем кулдаун пользователя"""
        if user_id in self.user_cooldowns:
            elapsed = datetime.datetime.now().timestamp() - self.user_cooldowns[user_id]
            cooldown = config.REPORTS_CONFIG["REPORT_COOLDOWN"]
            if elapsed < cooldown:
                return int(cooldown - elapsed)
        return None

    async def create_report_embed(self, report_data: dict) -> discord.Embed:
        """Создаем Embed для репорта"""
        report_type = "модератора" if report_data["type"] == "moderators" else "пользователя"
        color = (config.REPORTS_CONFIG["EMBED_COLORS"]["moderators"]
                 if report_data["type"] == "moderators"
                 else config.REPORTS_CONFIG["EMBED_COLORS"]["users"])

        embed = discord.Embed(
            title=f"📢 НОВЫЙ РЕПОРТ #{report_data['id']}",
            description=f"Репорт на **{report_type}**",
            color=color,
            timestamp=datetime.datetime.now()
        )

        # Основные поля
        embed.add_field(
            name="👤 Отправитель",
            value=f"{report_data['author']} ({report_data['author_id']})",
            inline=True
        )

        embed.add_field(
            name="🎯 Обвиняемый",
            value=f"{report_data['target_name']} ({report_data['target_id']})",
            inline=True
        )

        embed.add_field(
            name="📅 Дата",
            value=f"<t:{int(datetime.datetime.now().timestamp())}:F>",
            inline=True
        )

        # Описание
        embed.add_field(
            name="📝 Описание",
            value=report_data.get('description', 'Не указано')[:1024],
            inline=False
        )

        # Доказательства
        if report_data.get('evidence'):
            embed.add_field(
                name="📎 Доказательства",
                value=report_data['evidence'][:1024],
                inline=False
            )

        # Статус
        status_emoji = config.REPORTS_CONFIG["REPORT_EMOJIS"]["pending"]
        embed.add_field(
            name="📊 Статус",
            value=f"{status_emoji} Ожидает рассмотрения",
            inline=True
        )

        embed.set_footer(text=f"ID репорта: {report_data['id']}")

        return embed

    @commands.hybrid_command(
        name="report",
        description="Подать жалобу на пользователя или модератора"
    )
    @discord.app_commands.describe(
        report_type="Тип репорта (1 - пользователь, 2 - модератор)",
        target="Упоминание или ID пользователя",
        description="Описание нарушения",
        evidence="Доказательства (ссылка на фото/видео)"
    )
    async def report_command(self, ctx,
                             report_type: str,
                             target: str,
                             description: str,
                             evidence: Optional[str] = None):
        """Команда для подачи репорта"""

        # Проверка канала
        if not self.check_submission_channel(ctx.channel.id):
            correct_channel_id = config.REPORTS_CONFIG["SUBMISSION_CHANNEL"]
            correct_channel = self.bot.get_channel(correct_channel_id)

            if correct_channel:
                await ctx.send(
                    f"❌ Репорты можно подавать только в канале {correct_channel.mention}!",
                    ephemeral=True
                )
            else:
                await ctx.send(
                    "❌ Репорты можно подавать только в специальном канале!",
                    ephemeral=True
                )
            return

        # Проверка кулдауна
        cooldown_remaining = self.check_cooldown(ctx.author.id)
        if cooldown_remaining:
            await ctx.send(
                f"⏳ Вы можете подать следующий репорт через {cooldown_remaining} секунд!",
                ephemeral=True
            )
            return

        # Парсим тип репорта
        if report_type not in ["1", "2"]:
            await ctx.send(
                "❌ Неверный тип репорта! Используйте:\n"
                "• `1` - жалоба на пользователя\n"
                "• `2` - жалоба на модератора",
                ephemeral=True
            )
            return

        # Определяем тип
        is_mod_report = (report_type == "2")

        # Парсим цель
        target_member = None
        try:
            # Пробуем как упоминание
            if target.startswith('<@') and target.endswith('>'):
                target_id = target[2:-1].replace('!', '').replace('&', '')
                if target_id.isdigit():
                    target_member = ctx.guild.get_member(int(target_id))

            # Пробуем как ID
            elif target.isdigit():
                target_member = ctx.guild.get_member(int(target))

            # Пробуем найти по нику
            else:
                for member in ctx.guild.members:
                    if target.lower() in member.name.lower() or target.lower() in member.display_name.lower():
                        target_member = member
                        break

        except:
            target_member = None

        if not target_member:
            await ctx.send(
                "❌ Пользователь не найден! Укажите упоминание (@ник) или ID.",
                ephemeral=True
            )
            return

        # Проверка на репорт на самого себя
        if target_member.id == ctx.author.id:
            await ctx.send("❌ Нельзя подать репорт на самого себя!", ephemeral=True)
            return

        # Проверка типа репорта
        if is_mod_report and not self.is_moderator(target_member):
            await ctx.send(
                "❌ Этот пользователь не является модератором!\n"
                "Используйте `/report 1` для репорта на обычного пользователя.",
                ephemeral=True
            )
            return

        if not is_mod_report and self.is_moderator(target_member):
            await ctx.send(
                "❌ Этот пользователь является модератором!\n"
                "Используйте `/report 2` для репорта на модератора.",
                ephemeral=True
            )
            return

        # Проверка длины описания
        if len(description) > 2000:
            await ctx.send("❌ Описание слишком длинное (макс. 2000 символов)!", ephemeral=True)
            return

        # Создаем ID репорта
        self.report_counter += 1
        report_id = self.report_counter

        # Подготавливаем данные
        report_type_str = "moderators" if is_mod_report else "users"
        report_data = {
            "id": report_id,
            "type": report_type_str,
            "author": f"{ctx.author} ({ctx.author.id})",
            "author_id": ctx.author.id,
            "target_name": f"{target_member} ({target_member.id})",
            "target_id": target_member.id,
            "description": description,
            "evidence": evidence or "Не предоставлено",
            "channel_id": ctx.channel.id,
            "message_id": None,
            "status": "pending",
            "created_at": datetime.datetime.now().timestamp()
        }

        # Сохраняем репорт
        self.pending_reports[report_id] = report_data

        # Устанавливаем кулдаун
        self.user_cooldowns[ctx.author.id] = datetime.datetime.now().timestamp()

        # Получаем канал для отправки
        report_channel = await self.get_report_channel(report_type_str)
        if not report_channel:
            await ctx.send(
                "❌ Ошибка: канал для репортов не настроен!",
                ephemeral=True
            )
            return

        # Отправляем репорт
        try:
            embed = await self.create_report_embed(report_data)

            # Создаем View с кнопками для модераторов
            view = ReportActionsView(report_id, self)

            message = await report_channel.send(embed=embed, view=view)

            # Сохраняем ID сообщения
            report_data["message_id"] = message.id
            self.pending_reports[report_id] = report_data

            # Отправляем подтверждение автору
            confirm_embed = discord.Embed(
                title="✅ РЕПОРТ ОТПРАВЛЕН",
                description=f"Ваш репорт #{report_id} успешно отправлен!",
                color=0x2ecc71
            )
            confirm_embed.add_field(
                name="🎯 На кого",
                value=f"{target_member.mention}",
                inline=True
            )
            confirm_embed.add_field(
                name="📁 Куда",
                value=f"Канал: {report_channel.mention}",
                inline=True
            )
            confirm_embed.add_field(
                name="📝 Тип",
                value="На модератора" if is_mod_report else "На пользователя",
                inline=True
            )
            confirm_embed.set_footer(text="Модераторы рассмотрят ваш репорт в ближайшее время")

            await ctx.send(embed=confirm_embed, ephemeral=True)

        except Exception as e:
            print(f"Ошибка при отправке репорта: {e}")
            await ctx.send("❌ Произошла ошибка при отправке репорта!", ephemeral=True)

    @commands.hybrid_command(
        name="reportinfo",
        description="Информация о репорте"
    )
    @discord.app_commands.describe(
        report_id="ID репорта"
    )
    async def report_info(self, ctx, report_id: int):
        """Показать информацию о репорте"""

        if report_id not in self.pending_reports:
            await ctx.send("❌ Репорт с таким ID не найден!", ephemeral=True)
            return

        report_data = self.pending_reports[report_id]

        # Проверяем права
        if not (self.is_moderator(ctx.author) or ctx.author.id == report_data["author_id"]):
            await ctx.send("❌ У вас нет прав просматривать этот репорт!", ephemeral=True)
            return

        embed = discord.Embed(
            title=f"📄 ИНФОРМАЦИЯ О РЕПОРТЕ #{report_id}",
            color=0x3498db
        )

        embed.add_field(name="Автор", value=report_data["author"], inline=True)
        embed.add_field(name="Цель", value=report_data["target_name"], inline=True)
        embed.add_field(name="Тип", value="На модератора" if report_data["type"] == "moderators" else "На пользователя",
                        inline=True)
        embed.add_field(name="Описание", value=report_data["description"][:1000], inline=False)
        embed.add_field(name="Доказательства", value=report_data["evidence"][:500], inline=False)

        status_text = {
            "pending": "⏳ Ожидает",
            "approved": "✅ Принят",
            "rejected": "❌ Отклонен"
        }.get(report_data.get("status", "pending"), "⏳ Ожидает")

        embed.add_field(name="Статус", value=status_text, inline=True)

        if "processed_by" in report_data:
            embed.add_field(name="Обработал", value=report_data["processed_by"], inline=True)

        if "processed_at" in report_data:
            embed.add_field(
                name="Время обработки",
                value=f"<t:{report_data['processed_at']}:F>",
                inline=True
            )

        await ctx.send(embed=embed, ephemeral=True)

    @commands.hybrid_command(
        name="reports",
        description="Список активных репортов"
    )
    async def reports_list(self, ctx):
        """Показать список активных репортов"""

        if not self.is_moderator(ctx.author):
            await ctx.send("❌ Только модераторы могут просматривать список репортов!", ephemeral=True)
            return

        if not self.pending_reports:
            await ctx.send("📭 Нет активных репортов!", ephemeral=True)
            return

        embed = discord.Embed(
            title="📋 АКТИВНЫЕ РЕПОРТЫ",
            description=f"Всего активных репортов: {len(self.pending_reports)}",
            color=0x3498db
        )

        for report_id, report_data in list(self.pending_reports.items())[:10]:  # Ограничиваем 10 репортами
            status = "⏳" if report_data.get("status") == "pending" else "✅" if report_data.get(
                "status") == "approved" else "❌"
            embed.add_field(
                name=f"#{report_id} {status}",
                value=f"От: {report_data['author']}\nНа: {report_data['target_name']}",
                inline=False
            )

        if len(self.pending_reports) > 10:
            embed.set_footer(text=f"Показано 10 из {len(self.pending_reports)} репортов")

        await ctx.send(embed=embed, ephemeral=True)


class ReportActionsView(View):
    """View с кнопками для обработки репортов"""

    def __init__(self, report_id, cog):
        super().__init__(timeout=None)
        self.report_id = report_id
        self.cog = cog

    async def update_report_status(self, interaction: discord.Interaction, status: str):
        """Обновляем статус репорта"""

        # Проверяем права
        user_roles = [role.id for role in interaction.user.roles]
        moderator_roles = config.REPORTS_CONFIG["MODERATOR_ROLES"] + config.REPORTS_CONFIG["ADMIN_ROLES"]

        if not any(role_id in moderator_roles for role_id in user_roles):
            await interaction.response.send_message(
                "❌ Только модераторы могут обрабатывать репорты!",
                ephemeral=True
            )
            return

        if self.report_id not in self.cog.pending_reports:
            await interaction.response.send_message(
                "❌ Этот репорт уже был обработан или удален!",
                ephemeral=True
            )
            return

        report_data = self.cog.pending_reports[self.report_id]

        # Обновляем данные
        report_data["status"] = status
        report_data["processed_by"] = f"{interaction.user} ({interaction.user.id})"
        report_data["processed_at"] = int(datetime.datetime.now().timestamp())

        # Обновляем Embed
        embed = interaction.message.embeds[0]

        # Меняем цвет в зависимости от статуса
        color_map = {
            "approved": config.REPORTS_CONFIG["EMBED_COLORS"]["approved"],
            "rejected": config.REPORTS_CONFIG["EMBED_COLORS"]["rejected"],
            "pending": config.REPORTS_CONFIG["EMBED_COLORS"]["pending"]
        }

        embed.color = color_map.get(status, embed.color)

        # Обновляем поле статуса
        status_text = {
            "approved": f"{config.REPORTS_CONFIG['REPORT_EMOJIS']['approved']} Принят",
            "rejected": f"{config.REPORTS_CONFIG['REPORT_EMOJIS']['rejected']} Отклонен",
            "pending": f"{config.REPORTS_CONFIG['REPORT_EMOJIS']['pending']} Ожидает"
        }.get(status, "Неизвестно")

        for i, field in enumerate(embed.fields):
            if field.name == "📊 Статус":
                embed.set_field_at(i, name="📊 Статус", value=status_text, inline=True)
                break

        # Добавляем поле с обработавшим
        embed.add_field(
            name="👮‍♂️ Обработал",
            value=f"{interaction.user.mention}",
            inline=True
        )

        # Отключаем кнопки
        for child in self.children:
            child.disabled = True

        # Обновляем сообщение
        await interaction.message.edit(embed=embed, view=self)

        # Отправляем ответ
        await interaction.response.send_message(
            f"✅ Репорт #{self.report_id} отмечен как **{status}**!",
            ephemeral=True
        )

    @discord.ui.button(label="✅ Принять", style=discord.ButtonStyle.success, emoji="✅")
    async def approve_button(self, interaction: discord.Interaction, button: Button):
        await self.update_report_status(interaction, "approved")

    @discord.ui.button(label="❌ Отклонить", style=discord.ButtonStyle.danger, emoji="❌")
    async def reject_button(self, interaction: discord.Interaction, button: Button):
        await self.update_report_status(interaction, "rejected")

    @discord.ui.button(label="⚠️ Предупредить", style=discord.ButtonStyle.secondary, emoji="⚠️")
    async def warn_button(self, interaction: discord.Interaction, button: Button):
        # Проверяем права
        user_roles = [role.id for role in interaction.user.roles]
        moderator_roles = config.REPORTS_CONFIG["MODERATOR_ROLES"] + config.REPORTS_CONFIG["ADMIN_ROLES"]

        if not any(role_id in moderator_roles for role_id in user_roles):
            await interaction.response.send_message(
                "❌ Только модераторы могут обрабатывать репорты!",
                ephemeral=True
            )
            return

        # Открываем модал для предупреждения
        modal = WarnModal(self.report_id, self.cog)
        await interaction.response.send_modal(modal)


class WarnModal(Modal, title="Вынести предупреждение"):
    def __init__(self, report_id, cog):
        super().__init__()
        self.report_id = report_id
        self.cog = cog

        self.reason = TextInput(
            label="Причина предупреждения",
            placeholder="Опишите причину вынесения предупреждения...",
            style=TextStyle.paragraph,
            required=True,
            max_length=1000
        )
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        if self.report_id not in self.cog.pending_reports:
            await interaction.response.send_message(
                "❌ Этот репорт уже был обработан или удален!",
                ephemeral=True
            )
            return

        report_data = self.cog.pending_reports[self.report_id]

        # Здесь можно добавить логику выдачи предупреждения пользователю
        # Например, отправка DM или запись в БД

        await interaction.response.send_message(
            f"✅ Предупреждение вынесено пользователю!\n"
            f"**Причина:** {self.reason.value}",
            ephemeral=True
        )


async def setup(bot):
    await bot.add_cog(ReportSystem(bot))