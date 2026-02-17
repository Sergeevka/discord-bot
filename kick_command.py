import discord
from discord.ext import commands
from datetime import datetime, timedelta
from config import *
import traceback


class KickCommand(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db

    def is_moderator(self, user):
        """Проверка прав модератора"""
        if not hasattr(user, 'roles'):
            return False
        user_roles = [role.id for role in user.roles]
        return any(role in MODERATOR_ROLES + ADMIN_ROLES for role in user_roles)

    def format_moscow_time(self, dt):
        """Форматирование времени в МСК"""
        moscow_dt = dt + timedelta(hours=3) if dt.tzinfo is None else dt
        return f"<t:{int(moscow_dt.timestamp())}:F> (<t:{int(moscow_dt.timestamp())}:R>)"

    @commands.hybrid_command(
        name="kick",
        description="Кикнуть пользователя с сервера"
    )
    @discord.app_commands.describe(
        member="Пользователь для кика",
        reason="Причина кика",
        notify="Уведомить пользователя в ЛС"
    )
    @commands.has_any_role(*MODERATOR_ROLES, *ADMIN_ROLES)
    async def kick(self, ctx, member: discord.Member, *, reason: str = "Причина не указана", notify: bool = True):
        """Кик пользователя"""
        # Проверка прав
        if not self.is_moderator(ctx.author):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="У вас нет прав для использования этой команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Проверка что нельзя кикнуть себя
        if member.id == ctx.author.id:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Вы не можете кикнуть самого себя",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Проверка иерархии ролей
        if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Вы не можете кикнуть пользователя с равной или более высокой ролью",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Проверка что нельзя кикнуть владельца сервера
        if member.id == ctx.guild.owner_id:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Вы не можете кикнуть владельца сервера",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Проверка что нельзя кикнуть бота
        if member.bot:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Вы не можете кикнуть бота",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        try:
            moscow_time = datetime.utcnow() + timedelta(hours=3)

            # Отправка уведомления пользователю
            if notify:
                try:
                    user_embed = discord.Embed(
                        title="👢 ВЫ БЫЛИ ВЫГНАНЫ С СЕРВЕРА",
                        description=f"**Сервер:** {ctx.guild.name}\n"
                                    f"**Модератор:** {ctx.author.mention}\n"
                                    f"**Причина:** {reason}",
                        color=COLORS["WARNING"],
                        timestamp=moscow_time
                    )
                    user_embed.set_footer(text="Вы можете вернуться по приглашению")
                    await member.send(embed=user_embed)
                except:
                    pass  # Если ЛС закрыты

            # Создание embed для подтверждения
            confirm_embed = discord.Embed(
                title="👢 ПОДТВЕРЖДЕНИЕ КИКА",
                description=f"Вы собираетесь кикнуть пользователя {member.mention}",
                color=COLORS["WARNING"],
                timestamp=moscow_time
            )

            confirm_embed.add_field(name="👤 Пользователь",
                                    value=f"{member.mention}\n`{member.name}#{member.discriminator}`",
                                    inline=True)
            confirm_embed.add_field(name="🆔 ID", value=f"`{member.id}`", inline=True)
            confirm_embed.add_field(name="📝 Причина", value=reason, inline=False)
            confirm_embed.add_field(name="🛡️ Модератор", value=ctx.author.mention, inline=True)
            confirm_embed.add_field(name="📅 Время",
                                    value=f"<t:{int(moscow_time.timestamp())}:F>",
                                    inline=True)

            # Создание view с кнопками подтверждения
            view = ConfirmKickView(member, ctx.author, reason, self.db)

            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=confirm_embed, view=view)
            else:
                await ctx.send(embed=confirm_embed, view=view)

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await ctx.send(embed=embed, ephemeral=True)
            traceback.print_exc()


class ConfirmKickView(discord.ui.View):
    """View для подтверждения кика"""

    def __init__(self, member, moderator, reason, db):
        super().__init__(timeout=60)
        self.member = member
        self.moderator = moderator
        self.reason = reason
        self.db = db

    async def log_kick_action(self, guild):
        """Логирование кика в канал MODERATION"""
        try:
            channel_id = LOG_CHANNELS.get("MODERATION")
            if not channel_id:
                return

            channel = guild.get_channel(channel_id)
            if not channel:
                return

            moscow_time = datetime.utcnow() + timedelta(hours=3)

            log_embed = discord.Embed(
                title="👢 ПОЛЬЗОВАТЕЛЬ ВЫГНАН",
                description=f"Пользователь {self.member.mention} был кикнут с сервера",
                color=COLORS["WARNING"],
                timestamp=moscow_time
            )

            log_embed.add_field(name="👤 Пользователь",
                                value=f"{self.member.mention}\n`{self.member.name}#{self.member.discriminator}`",
                                inline=True)
            log_embed.add_field(name="🆔 ID", value=f"`{self.member.id}`", inline=True)
            log_embed.add_field(name="📝 Причина", value=self.reason, inline=False)
            log_embed.add_field(name="🛡️ Модератор", value=self.moderator.mention, inline=True)
            log_embed.add_field(name="📅 Время",
                                value=f"<t:{int(moscow_time.timestamp())}:F>",
                                inline=True)

            log_embed.set_thumbnail(url=self.member.display_avatar.url)
            log_embed.set_footer(text=f"ID пользователя: {self.member.id}")

            await channel.send(embed=log_embed)

        except Exception as e:
            print(f"Ошибка при логировании кика: {e}")

    @discord.ui.button(label="✅ Подтвердить", style=discord.ButtonStyle.danger, row=0)
    async def confirm_kick(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Подтверждение кика"""
        # Проверка что нажал тот же модератор
        if interaction.user.id != self.moderator.id:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Только инициатор может подтвердить кик",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        await interaction.response.defer()

        try:
            # Кик пользователя
            await self.member.kick(reason=f"Кикнут {self.moderator.name}: {self.reason}")

            # Сохраняем в базу данных
            kick_id = self.db.add_punishment(
                user_id=self.member.id,
                username=f"{self.member.name}#{self.member.discriminator}",
                moderator_id=self.moderator.id,
                moderator_name=f"{self.moderator.name}#{self.moderator.discriminator}",
                punishment_type="kick",
                reason=self.reason,
                guild_id=interaction.guild.id
            )

            moscow_time = datetime.utcnow() + timedelta(hours=3)

            # Создание embed для результата
            result_embed = discord.Embed(
                title="✅ ПОЛЬЗОВАТЕЛЬ УСПЕШНО ВЫГНАН",
                description=f"Пользователь {self.member.mention} был кикнут с сервера",
                color=COLORS["SUCCESS"],
                timestamp=moscow_time
            )

            result_embed.add_field(name="👤 Пользователь",
                                   value=f"{self.member.mention}\n`{self.member.name}#{self.member.discriminator}`",
                                   inline=True)
            result_embed.add_field(name="🆔 ID", value=f"`{self.member.id}`", inline=True)
            result_embed.add_field(name="📝 Причина", value=self.reason, inline=False)
            result_embed.add_field(name="🛡️ Модератор", value=self.moderator.mention, inline=True)
            result_embed.add_field(name="📅 Время",
                                   value=f"<t:{int(moscow_time.timestamp())}:F>",
                                   inline=True)
            result_embed.add_field(name="🔢 ID наказания", value=f"`#{kick_id}`", inline=True)

            result_embed.set_thumbnail(url=self.member.display_avatar.url)
            result_embed.set_footer(text=f"ID пользователя: {self.member.id} • Время МСК")

            # Обновляем сообщение
            await interaction.message.edit(embed=result_embed, view=None)

            # Логирование в канал MODERATION
            await self.log_kick_action(interaction.guild)

            # Отправляем подтверждение
            await interaction.followup.send("✅ Кик выполнен успешно!", ephemeral=True)

        except discord.Forbidden:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="У бота нет прав для кика пользователя",
                color=COLORS["ERROR"]
            )
            await interaction.message.edit(embed=embed, view=None)
            await interaction.followup.send("❌ Недостаточно прав для кика", ephemeral=True)

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка при кике: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            await interaction.message.edit(embed=embed, view=None)
            await interaction.followup.send(f"❌ Ошибка: {str(e)[:100]}", ephemeral=True)
            traceback.print_exc()

    @discord.ui.button(label="❌ Отмена", style=discord.ButtonStyle.secondary, row=0)
    async def cancel_kick(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Отмена кика"""
        if interaction.user.id != self.moderator.id:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Только инициатор может отменить кик",
                color=COLORS["ERROR"]
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        embed = discord.Embed(
            title="❌ КИК ОТМЕНЕН",
            description="Действие было отменено модератором",
            color=COLORS["ERROR"]
        )
        await interaction.response.edit_message(embed=embed, view=None)

    async def on_timeout(self):
        """Обработка таймаута"""
        try:
            embed = discord.Embed(
                title="⏰ ВРЕМЯ ИСТЕКЛО",
                description="Время на подтверждение кика истекло",
                color=COLORS["WARNING"]
            )
            await self.message.edit(embed=embed, view=None)
        except:
            pass


async def setup(bot):
    await bot.add_cog(KickCommand(bot))